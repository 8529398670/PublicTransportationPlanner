"""Paid fares: what a person actually paid for a ride, kept as a log. The
Fares screen and the planner's estimates can then be checked against it, and
a suggested rate is worked out from it (app/routes/paid_fares.py).

Each person's own are theirs alone; deleting is soft and undone within the
usual window.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date , datetime

from app.core import encryption
from app.core.db import BUCKET_PAID_FARES , Record , Store
from app.journey.model import MODES
from app.models import RestoreGoneError , deleted_long_ago , from_iso , mark_deleted , to_iso , unmark_deleted , utc_now
from app.models import users
from app.models.user_data import register_user_data_records

PLACE_MAX = 200
NOTES_MAX = 1000
AMOUNT_MAX = 1e9
METERS_MAX = 2e7
MINUTES_MAX = 1e6
# Paid fares one person may keep (deleted ones not counted).
PAID_FARES_MAX = 5000


class BadPaidFareError( ValueError ):
    """A field that cannot be stored."""


class PaidFareLimitError( Exception ):
    def __init__( self ) -> None:
        super().__init__( f"you can keep at most {PAID_FARES_MAX} paid fares; delete some first" )


@dataclass
class PaidFare:
    id: str
    user_id: int
    mode: str
    country: str
    currency: str
    amount: float
    cash: bool
    paid_on: str
    origin: str
    destination: str
    meters: float | None
    minutes: float | None
    notes: str
    trip_id: str | None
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
            "name": f"{self.paid_on} {self.id}" ,
            "user_id": self.user_id ,
            "mode": self.mode ,
            "country": self.country ,
            "currency": self.currency ,
            "amount": self.amount ,
            "cash": self.cash ,
            "paid_on": self.paid_on ,
            "origin": self.origin ,
            "destination": self.destination ,
            "meters": self.meters ,
            "minutes": self.minutes ,
            "notes": self.notes ,
            "trip_id": self.trip_id ,
            "created_at": to_iso( self.created_at ) ,
            "updated_at": to_iso( self.updated_at ) ,
            "deleted_at": to_iso( self.deleted_at ) ,
            "deleted_by": self.deleted_by ,
        }

    @classmethod
    def from_record( cls , record: Record ) -> "PaidFare":
        return cls(
            id=record[ "id" ] ,
            user_id=record[ "user_id" ] ,
            mode=record[ "mode" ] ,
            country=record.get( "country" , "" ) ,
            currency=record[ "currency" ] ,
            amount=float( record[ "amount" ] ) ,
            cash=bool( record.get( "cash" , False ) ) ,
            paid_on=record[ "paid_on" ] ,
            origin=record.get( "origin" , "" ) ,
            destination=record.get( "destination" , "" ) ,
            meters=record.get( "meters" ) ,
            minutes=record.get( "minutes" ) ,
            notes=record.get( "notes" , "" ) ,
            trip_id=record.get( "trip_id" ) ,
            created_at=from_iso( record[ "created_at" ] ) ,
            updated_at=from_iso( record[ "updated_at" ] ) ,
            deleted_at=from_iso( record.get( "deleted_at" ) ) ,
            deleted_by=record.get( "deleted_by" ) ,
        )


def clean_mode( mode: str ) -> str:
    if mode not in MODES:
        raise BadPaidFareError( "that is not a mode" )
    return mode


def clean_country( code: str ) -> str:
    cleaned = code.strip().upper()
    if cleaned and ( len( cleaned ) != 2 or not cleaned.isascii() or not cleaned.isalpha() ):
        raise BadPaidFareError( "a country is a 2-letter ISO 3166 code, or empty" )
    return cleaned


def clean_currency( currency: str ) -> str:
    cleaned = currency.strip().upper()
    if len( cleaned ) != 3 or not cleaned.isascii() or not cleaned.isalpha():
        raise BadPaidFareError( "a currency is a 3-letter code" )
    return cleaned


def clean_amount( amount: float ) -> float:
    value = float( amount )
    if not math.isfinite( value ) or value < 0 or value > AMOUNT_MAX:
        raise BadPaidFareError( f"the amount must be between 0 and {AMOUNT_MAX:g}" )
    return value


def clean_date( text: str ) -> str:
    try:
        return date.fromisoformat( text.strip() ).isoformat()
    except ValueError:
        raise BadPaidFareError( "the date must be a real date, YYYY-MM-DD" ) from None


def clean_place( text: str ) -> str:
    cleaned = " ".join( text.split() )
    if len( cleaned ) > PLACE_MAX:
        raise BadPaidFareError( f"a place name may have at most {PLACE_MAX} characters" )
    return cleaned


def clean_notes( text: str ) -> str:
    cleaned = text.strip()
    if len( cleaned ) > NOTES_MAX:
        raise BadPaidFareError( f"notes may have at most {NOTES_MAX} characters" )
    return cleaned


def clean_meters( meters: float | None ) -> float | None:
    if meters is None:
        return None
    value = float( meters )
    if not math.isfinite( value ) or value < 0 or value > METERS_MAX:
        raise BadPaidFareError( "the distance must be 0 or more meters" )
    return value


def clean_minutes( minutes: float | None ) -> float | None:
    if minutes is None:
        return None
    value = float( minutes )
    if not math.isfinite( value ) or value <= 0 or value > MINUTES_MAX:
        raise BadPaidFareError( "the minutes must be more than 0" )
    return value


def create_paid_fare(
    store: Store , user_id: int , mode: str , country: str , currency: str , amount: float , cash: bool , paid_on: str ,
    origin: str = "" , destination: str = "" , meters: float | None = None , minutes: float | None = None ,
    notes: str = "" , trip_id: str | None = None ,
) -> PaidFare:
    """Raises BadPaidFareError or PaidFareLimitError."""
    now = utc_now()
    fare = PaidFare(
        id=encryption.url_token( 12 ) , user_id=user_id , mode=clean_mode( mode ) , country=clean_country( country ) ,
        currency=clean_currency( currency ) , amount=clean_amount( amount ) , cash=bool( cash ) , paid_on=clean_date( paid_on ) ,
        origin=clean_place( origin ) , destination=clean_place( destination ) , meters=clean_meters( meters ) ,
        minutes=clean_minutes( minutes ) , notes=clean_notes( notes ) , trip_id=( trip_id or "" ).strip()[ :64 ] or None ,
        created_at=now , updated_at=now ,
    )
    with store.transaction() as transaction:
        kept = sum( 1 for _ , record in transaction.all( BUCKET_PAID_FARES ) if record[ "user_id" ] == user_id and record.get( "deleted_at" ) is None )
        if kept >= PAID_FARES_MAX:
            raise PaidFareLimitError()
        transaction.put( BUCKET_PAID_FARES , fare.id , fare.to_record() )
    return fare


def get_paid_fare( store: Store , fare_id: str ) -> PaidFare | None:
    record = store.get( BUCKET_PAID_FARES , fare_id )
    return None if record is None else PaidFare.from_record( record )


def list_paid_fares( store: Store , user_id: int | None = None ) -> list[ PaidFare ]:
    """Paid fares not deleted, newest paid_on first; only user_id's when given."""
    found = [ PaidFare.from_record( record ) for _ , record in store.all( BUCKET_PAID_FARES ) ]
    found = [ fare for fare in found if not fare.deleted and ( user_id is None or fare.user_id == user_id ) ]
    return sorted( found , key=lambda fare: ( fare.paid_on , fare.created_at ) , reverse=True )


def update_paid_fare( store: Store , fare_id: str , changes: dict[ str , object ] ) -> PaidFare | None:
    """Changes the fields named in changes (the keys of create_paid_fare's
    arguments, less the id and the person); the rest stay. None when there is
    no such fare or it is deleted. Raises BadPaidFareError."""
    cleaners = {
        "mode": clean_mode , "country": clean_country , "currency": clean_currency , "amount": clean_amount ,
        "cash": bool , "paid_on": clean_date , "origin": clean_place , "destination": clean_place ,
        "meters": clean_meters , "minutes": clean_minutes , "notes": clean_notes ,
        "trip_id": lambda value: ( str( value or "" ).strip()[ :64 ] or None ) ,
    }
    cleaned = { key: cleaners[ key ]( value ) for key , value in changes.items() }  # type: ignore[operator]
    found = False

    def mutate( record: Record ) -> None:
        nonlocal found
        if record.get( "deleted_at" ) is not None:
            return
        found = True
        record.update( cleaned )
        record[ "name" ] = f"{record[ 'paid_on' ]} {record[ 'id' ]}"
        record[ "updated_at" ] = to_iso( utc_now() )

    record = store.update_value( BUCKET_PAID_FARES , fare_id , mutate )
    if record is None or not found:
        return None
    return PaidFare.from_record( record )


def delete_paid_fare( store: Store , fare_id: str , actor_id: int ) -> bool:
    """Soft delete. False when there is none or it is already deleted."""
    found = False

    def mutate( record: Record ) -> None:
        nonlocal found
        found = record.get( "deleted_at" ) is None
        mark_deleted( record , actor_id )

    return store.update_value( BUCKET_PAID_FARES , fare_id , mutate ) is not None and found


def restore_paid_fare( store: Store , fare_id: str , actor_id: int , actor_is_admin: bool ) -> PaidFare:
    """Undo delete_paid_fare. Raises a RestoreError when it may not happen."""
    with store.transaction() as transaction:
        record = transaction.get( BUCKET_PAID_FARES , fare_id )
        if record is None:
            raise RestoreGoneError()
        unmark_deleted( record , actor_id , actor_is_admin , users.owner_id_tx( transaction ) )
        record[ "updated_at" ] = to_iso( utc_now() )
        transaction.put( BUCKET_PAID_FARES , fare_id , record )
    return PaidFare.from_record( record )


def sweep_paid_fares( store: Store ) -> int:
    """Removes paid fares deleted past their undo window, and those of
    accounts that have gone."""
    accounts = { user.id for user in users.list_users( store ) }
    return store.delete_where( BUCKET_PAID_FARES , lambda key , record: deleted_long_ago( record ) or record[ "user_id" ] not in accounts )


# --- what the log says -------------------------------------------------------


def median( values: list[ float ] ) -> float | None:
    if not values:
        return None
    ordered = sorted( values )
    middle = len( ordered ) // 2
    return ordered[ middle ] if len( ordered ) % 2 else ( ordered[ middle - 1 ] + ordered[ middle ] ) / 2


# A distance this short says nothing about a price per kilometre.
KM_MIN_METERS = 500
FIT_MIN_ENTRIES = 3
HISTORY_MAX = 200


def per_km( fare: PaidFare ) -> float | None:
    if fare.meters is None or fare.meters < KM_MIN_METERS:
        return None
    return fare.amount / ( fare.meters / 1000 )


def suggest_rate( fares: list[ PaidFare ] ) -> dict[ str , float ]:
    """A rate in the Fares screen's shape from fares of one mode and
    currency. With three or more that have a distance, amount = base +
    per_km * km by least squares, both kept at 0 or more; a fit that wants a
    negative base (or a negative slope) is dropped for no base and the median
    per km. With fewer, no base and the median per km."""
    kms = [ ( fare.meters / 1000 , fare.amount ) for fare in fares if fare.meters is not None and fare.meters >= KM_MIN_METERS ]
    typical = median( [ amount / km for km , amount in kms ] )
    base , slope = 0.0 , typical or 0.0
    if len( kms ) >= FIT_MIN_ENTRIES:
        mean_x = sum( km for km , _ in kms ) / len( kms )
        mean_y = sum( amount for _ , amount in kms ) / len( kms )
        spread = sum( ( km - mean_x ) ** 2 for km , _ in kms )
        if spread > 0:
            fitted = sum( ( km - mean_x ) * ( amount - mean_y ) for km , amount in kms ) / spread
            intercept = mean_y - fitted * mean_x
            if fitted >= 0 and intercept >= 0:
                base , slope = intercept , fitted
    return {
        "base": round( base , 4 ) , "per_km": round( slope , 4 ) , "per_min": 0.0 ,
        "minimum": round( min( ( fare.amount for fare in fares ) , default=0.0 ) , 4 ) ,
    }


# "Duplicate a person" copies a person's paid fares (not the deleted ones).
register_user_data_records( "paid_fares" , BUCKET_PAID_FARES , name_max=120 )
