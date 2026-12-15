"""Observations: one record per thing seen at a time -- a price, how long a trip
took, how late a train ran. They come from a person's own sightings ("I saw
this fare") and from the checks of watched trips (app/models/watches.py,
app/routes/watches.py), and they are what the outlook (app/models/outlook.py)
is worked out from.

Each person's own are theirs alone. Only a person's own sightings (source
"seen") are edited and deleted by them, softly and undone within the usual
window; the ones a check recorded are only ever removed with their trip, or
when they are old.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date , datetime , timedelta

from app.core import encryption
from app.core.db import BUCKET_OBSERVATIONS , Record , Store
from app.journey.model import MODES
from app.models import RestoreGoneError , deleted_long_ago , from_iso , mark_deleted , to_iso , unmark_deleted , utc_now
from app.models import users
from app.models.user_data import register_user_data_records

KINDS = ( "price" , "duration" , "delay" )
SOURCES = ( "seen" , "watch" , "travelpayouts" , "serpapi" , "parsebot" , "coaches" , "amtraker" , "transitous" , "plan" )
SEEN = "seen"

PLACE_MAX = 200
ROUTE_MAX = 420
TEXT_MAX = 100
NOTES_MAX = 1000
LINK_MAX = 500
VALUE_MAX = 1e9
# Observations one person may keep (deleted ones not counted). A check that
# would pass this records nothing more instead of failing.
OBSERVATIONS_MAX = 50000
# Recorded observations (not a person's sightings) older than this are dropped.
KEEP_DAYS = 800


class BadObservationError( ValueError ):
    """A field that cannot be stored."""


class ObservationLimitError( Exception ):
    def __init__( self ) -> None:
        super().__init__( f"you can keep at most {OBSERVATIONS_MAX} observations; delete some first" )


@dataclass
class Observation:
    id: str
    user_id: int
    kind: str
    mode: str
    route: str
    origin: str
    destination: str
    travel_date: str
    observed_at: datetime
    days_ahead: int | None
    value: float
    currency: str
    carrier: str
    number: str
    fare_class: str
    source: str
    trip_id: str | None
    notes: str
    cached: bool
    depart_hour: int | None
    link: str
    lat: float | None
    lon: float | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None
    deleted_by: int | None = None

    @property
    def deleted( self ) -> bool:
        return self.deleted_at is not None

    def to_record( self ) -> Record:
        return {
            "id": self.id ,
            # The label "duplicate a person" and mirrors tell records apart by.
            "name": f"{self.route} {self.id}" ,
            "user_id": self.user_id ,
            "kind": self.kind ,
            "mode": self.mode ,
            "route": self.route ,
            "origin": self.origin ,
            "destination": self.destination ,
            "travel_date": self.travel_date ,
            "observed_at": to_iso( self.observed_at ) ,
            "days_ahead": self.days_ahead ,
            "value": self.value ,
            "currency": self.currency ,
            "carrier": self.carrier ,
            "number": self.number ,
            "fare_class": self.fare_class ,
            "source": self.source ,
            "trip_id": self.trip_id ,
            "notes": self.notes ,
            "cached": self.cached ,
            "depart_hour": self.depart_hour ,
            "link": self.link ,
            "lat": self.lat ,
            "lon": self.lon ,
            "created_at": to_iso( self.created_at ) ,
            "updated_at": to_iso( self.updated_at ) ,
            "deleted_at": to_iso( self.deleted_at ) ,
            "deleted_by": self.deleted_by ,
        }

    @classmethod
    def from_record( cls , record: Record ) -> "Observation":
        return cls(
            id=record[ "id" ] , user_id=record[ "user_id" ] , kind=record[ "kind" ] , mode=record[ "mode" ] ,
            route=record.get( "route" , "" ) , origin=record.get( "origin" , "" ) , destination=record.get( "destination" , "" ) ,
            travel_date=record.get( "travel_date" , "" ) , observed_at=from_iso( record[ "observed_at" ] ) ,
            days_ahead=record.get( "days_ahead" ) , value=float( record[ "value" ] ) , currency=record.get( "currency" , "" ) ,
            carrier=record.get( "carrier" , "" ) , number=record.get( "number" , "" ) , fare_class=record.get( "fare_class" , "" ) ,
            source=record.get( "source" , SEEN ) , trip_id=record.get( "trip_id" ) , notes=record.get( "notes" , "" ) ,
            cached=bool( record.get( "cached" , False ) ) , depart_hour=record.get( "depart_hour" ) , link=record.get( "link" , "" ) ,
            lat=record.get( "lat" ) , lon=record.get( "lon" ) ,
            created_at=from_iso( record[ "created_at" ] ) , updated_at=from_iso( record[ "updated_at" ] ) ,
            deleted_at=from_iso( record.get( "deleted_at" ) ) , deleted_by=record.get( "deleted_by" ) ,
        )


# --- cleaning ----------------------------------------------------------------


def clean_kind( kind: str ) -> str:
    if kind not in KINDS:
        raise BadObservationError( "a kind is price, duration or delay" )
    return kind


def clean_mode( mode: str ) -> str:
    if mode not in MODES:
        raise BadObservationError( "that is not a mode" )
    return mode


def clean_source( source: str ) -> str:
    if source not in SOURCES:
        raise BadObservationError( "that is not a source" )
    return source


def clean_place( text: str ) -> str:
    cleaned = " ".join( str( text or "" ).split() )
    if len( cleaned ) > PLACE_MAX:
        raise BadObservationError( f"a place name may have at most {PLACE_MAX} characters" )
    return cleaned


def clean_text( text: str , what: str ) -> str:
    cleaned = " ".join( str( text or "" ).split() )
    if len( cleaned ) > TEXT_MAX:
        raise BadObservationError( f"{what} may have at most {TEXT_MAX} characters" )
    return cleaned


def clean_notes( text: str ) -> str:
    cleaned = str( text or "" ).strip()
    if len( cleaned ) > NOTES_MAX:
        raise BadObservationError( f"notes may have at most {NOTES_MAX} characters" )
    return cleaned


def clean_currency( currency: str , kind: str ) -> str:
    cleaned = str( currency or "" ).strip().upper()
    if kind != "price":
        return ""
    if len( cleaned ) != 3 or not cleaned.isascii() or not cleaned.isalpha():
        raise BadObservationError( "a currency is a 3-letter code" )
    return cleaned


def clean_value( value: float , kind: str ) -> float:
    number = float( value )
    low = -1e6 if kind == "delay" else 0.0   # a train can run early
    if not math.isfinite( number ) or number < low or number > VALUE_MAX:
        raise BadObservationError( f"the value must be between {low:g} and {VALUE_MAX:g}" )
    return number


def clean_travel_date( text: str ) -> str:
    cleaned = str( text or "" ).strip()
    if not cleaned:
        return ""
    try:
        return date.fromisoformat( cleaned ).isoformat()
    except ValueError:
        raise BadObservationError( "the travel date must be a real date, YYYY-MM-DD" ) from None


def clean_hour( hour: int | None ) -> int | None:
    if hour is None:
        return None
    if not 0 <= int( hour ) <= 23:
        raise BadObservationError( "the hour must be 0-23" )
    return int( hour )


def clean_coordinate( value: float | None , limit: float ) -> float | None:
    if value is None:
        return None
    number = float( value )
    if not math.isfinite( number ) or abs( number ) > limit:
        raise BadObservationError( "that is not a coordinate" )
    return round( number , 5 )


def route_key( origin: str , destination: str ) -> str:
    """The route as one key: "CMH→MDW" for codes, "Columbus→Chicago" for
    names. A code (3-4 letters or digits, no spaces) is upper-cased; a name
    is kept as written, and compared in any case (same_route)."""

    def part( text: str ) -> str:
        cleaned = " ".join( text.split() )
        return cleaned.upper() if 2 <= len( cleaned ) <= 4 and cleaned.isalnum() and cleaned.isascii() else cleaned

    return f"{part( origin )}→{part( destination )}"[ :ROUTE_MAX ]


def same_route( one: str , other: str ) -> bool:
    return " ".join( one.split() ).casefold() == " ".join( other.split() ).casefold()


def days_ahead_of( travel_date: str , observed_at: datetime ) -> int | None:
    if not travel_date:
        return None
    return ( date.fromisoformat( travel_date ) - observed_at.date() ).days


# --- writing -----------------------------------------------------------------


def build( user_id: int , kind: str , mode: str , origin: str , destination: str , value: float , * , currency: str = "" ,
           travel_date: str = "" , carrier: str = "" , number: str = "" , fare_class: str = "" , source: str = SEEN ,
           trip_id: str | None = None , notes: str = "" , cached: bool = False , depart_hour: int | None = None ,
           link: str = "" , lat: float | None = None , lon: float | None = None , observed_at: datetime | None = None , route: str = "" ) -> Observation:
    """An Observation, checked, not yet stored. Raises BadObservationError."""
    now = utc_now()
    seen_at = observed_at or now
    cleaned_kind = clean_kind( kind )
    cleaned_origin , cleaned_destination = clean_place( origin ) , clean_place( destination )
    if not cleaned_origin or not cleaned_destination:
        raise BadObservationError( "a route needs a from and a to" )
    travel = clean_travel_date( travel_date )
    return Observation(
        id=encryption.url_token( 12 ) , user_id=user_id , kind=cleaned_kind , mode=clean_mode( mode ) ,
        route=( route or route_key( cleaned_origin , cleaned_destination ) )[ :ROUTE_MAX ] , origin=cleaned_origin , destination=cleaned_destination ,
        travel_date=travel , observed_at=seen_at , days_ahead=days_ahead_of( travel , seen_at ) , value=clean_value( value , cleaned_kind ) ,
        currency=clean_currency( currency , cleaned_kind ) , carrier=clean_text( carrier , "a carrier" ) , number=clean_text( number , "a number" ) ,
        fare_class=clean_text( fare_class , "a class" ) , source=clean_source( source ) , trip_id=( trip_id or "" ).strip()[ :64 ] or None ,
        notes=clean_notes( notes ) , cached=bool( cached ) , depart_hour=clean_hour( depart_hour ) , link=str( link or "" ).strip()[ :LINK_MAX ] ,
        lat=clean_coordinate( lat , 90 ) , lon=clean_coordinate( lon , 180 ) , created_at=now , updated_at=now ,
    )


def _kept( transaction , user_id: int ) -> int:
    return sum( 1 for _ , record in transaction.all( BUCKET_OBSERVATIONS ) if record[ "user_id" ] == user_id and record.get( "deleted_at" ) is None )


def create_observation( store: Store , user_id: int , * args , ** fields ) -> Observation:
    """Stores one, as build makes it. Raises BadObservationError or
    ObservationLimitError."""
    observation = build( user_id , * args , ** fields )
    with store.transaction() as transaction:
        if _kept( transaction , user_id ) >= OBSERVATIONS_MAX:
            raise ObservationLimitError()
        transaction.put( BUCKET_OBSERVATIONS , observation.id , observation.to_record() )
    return observation


def record_many( store: Store , user_id: int , items: list[ Observation ] ) -> int:
    """Stores observations a check made, as many as fit under the limit;
    the count stored."""
    if not items:
        return 0
    with store.transaction() as transaction:
        room = max( 0 , OBSERVATIONS_MAX - _kept( transaction , user_id ) )
        for item in items[ :room ]:
            transaction.put( BUCKET_OBSERVATIONS , item.id , item.to_record() )
    return min( room , len( items ) )


def get_observation( store: Store , observation_id: str ) -> Observation | None:
    record = store.get( BUCKET_OBSERVATIONS , observation_id )
    return None if record is None else Observation.from_record( record )


def list_observations( store: Store , user_id: int | None = None ) -> list[ Observation ]:
    """Observations not deleted, newest first; only user_id's when given."""
    found = [ Observation.from_record( record ) for _ , record in store.all( BUCKET_OBSERVATIONS ) ]
    found = [ item for item in found if not item.deleted and ( user_id is None or item.user_id == user_id ) ]
    return sorted( found , key=lambda item: ( item.observed_at , item.created_at ) , reverse=True )


def update_observation( store: Store , observation_id: str , changes: dict[ str , object ] ) -> Observation | None:
    """Changes the fields of a sighting named in changes (mode, origin,
    destination, travel_date, value, currency, carrier, number, fare_class,
    notes); the rest stay. None when there is none, it is deleted, or it is
    not a person's own sighting. Raises BadObservationError."""
    found = False
    cleaned_changes = dict( changes )

    def mutate( record: Record ) -> None:
        nonlocal found
        if record.get( "deleted_at" ) is not None or record.get( "source" ) != SEEN:
            return
        found = True
        kind = record[ "kind" ]
        for key , value in cleaned_changes.items():
            if key == "mode":
                record[ key ] = clean_mode( str( value ) )
            elif key in ( "origin" , "destination" ):
                record[ key ] = clean_place( str( value ) )
            elif key == "travel_date":
                record[ key ] = clean_travel_date( str( value ) )
            elif key == "value":
                record[ key ] = clean_value( float( value ) , kind )  # type: ignore[arg-type]
            elif key == "currency":
                record[ key ] = clean_currency( str( value ) , kind )
            elif key in ( "carrier" , "number" , "fare_class" ):
                record[ key ] = clean_text( str( value ) , key )
            elif key == "notes":
                record[ key ] = clean_notes( str( value ) )
            elif key in ( "lat" , "lon" ):
                record[ key ] = clean_coordinate( value , 90 if key == "lat" else 180 )  # type: ignore[arg-type]
        if not record[ "origin" ] or not record[ "destination" ]:
            raise BadObservationError( "a route needs a from and a to" )
        record[ "route" ] = route_key( record[ "origin" ] , record[ "destination" ] )
        record[ "name" ] = f"{record[ 'route' ]} {record[ 'id' ]}"
        record[ "days_ahead" ] = days_ahead_of( record[ "travel_date" ] , from_iso( record[ "observed_at" ] ) )
        record[ "updated_at" ] = to_iso( utc_now() )

    record = store.update_value( BUCKET_OBSERVATIONS , observation_id , mutate )
    if record is None or not found:
        return None
    return Observation.from_record( record )


def delete_observation( store: Store , observation_id: str , actor_id: int ) -> bool:
    """Soft delete of a sighting. False when there is none, it is not a
    sighting, or it is already deleted."""
    found = False

    def mutate( record: Record ) -> None:
        nonlocal found
        found = record.get( "deleted_at" ) is None and record.get( "source" ) == SEEN
        if found:
            mark_deleted( record , actor_id )

    return store.update_value( BUCKET_OBSERVATIONS , observation_id , mutate ) is not None and found


def restore_observation( store: Store , observation_id: str , actor_id: int , actor_is_admin: bool ) -> Observation:
    """Undo delete_observation. Raises a RestoreError when it may not happen."""
    with store.transaction() as transaction:
        record = transaction.get( BUCKET_OBSERVATIONS , observation_id )
        if record is None:
            raise RestoreGoneError()
        unmark_deleted( record , actor_id , actor_is_admin , users.owner_id_tx( transaction ) )
        record[ "updated_at" ] = to_iso( utc_now() )
        transaction.put( BUCKET_OBSERVATIONS , observation_id , record )
    return Observation.from_record( record )


def sweep_observations( store: Store ) -> int:
    """Removes observations deleted past their undo window, those of accounts
    that have gone, and the ones a check recorded more than KEEP_DAYS ago."""
    accounts = { user.id for user in users.list_users( store ) }
    cutoff = to_iso( utc_now() - timedelta( days=KEEP_DAYS ) ) or ""

    def gone( key: object , record: Record ) -> bool:
        if deleted_long_ago( record ) or record[ "user_id" ] not in accounts:
            return True
        return record.get( "source" ) != SEEN and str( record.get( "observed_at" , "" ) ) < cutoff

    return store.delete_where( BUCKET_OBSERVATIONS , gone )


def delete_for_trip( store: Store , user_id: int , trip_id: str ) -> int:
    """Removes what checks recorded for a trip (never a person's sightings)."""
    return store.delete_where(
        BUCKET_OBSERVATIONS ,
        lambda key , record: record[ "user_id" ] == user_id and record.get( "trip_id" ) == trip_id and record.get( "source" ) != SEEN ,
    )


# "Duplicate a person" copies a person's observations (not the deleted ones).
register_user_data_records( "observations" , BUCKET_OBSERVATIONS , name_max=ROUTE_MAX + 20 )
