"""What was seen of a price, a duration or a delay (app/models/observations.py):
the prices a person logs when they see one ("Log a price I saw"), what the
checks of watched trips recorded, and the outlook for a route that they add up
to (app/models/outlook.py). Everyone has their own, and someone else's answers
404. Deleting a sighting is soft and restore undoes it.
"""
from __future__ import annotations

from typing import Annotated , ClassVar , Literal

from msgspec import Meta
from starlette.requests import Request

from app.apidocs import PATH , QUERY , Reply , route
from app.apidocs import Request as RequestType
from app.core.logs import KIND_ADMIN
from app.core.security import actor_from
from app.journey import fares as journey_fares
from app.journey.model import MODES
from app.journey.setup import country_at
from app.models import RestoreError
from app.models import observations as models
from app.models import outlook as outlook_model
from app.routes.admin import OkReply
from app.routes.helpers import DateTime , Dir , Page , Paged , Refused , get_store , match_rows , restore_refusal , sorted_page
from app.routes.logs import audit

NO_SUCH = "no such observation"
NOT_YOURS_TO_CHANGE = "only a price you logged yourself can be changed or deleted"
Mode = Literal[ tuple( MODES ) ]  # type: ignore[valid-type]
Kind = Literal[ "price" , "duration" , "delay" ]
CURRENCY_ERROR = "currency must be a 3-letter code"
DATE_ERROR = "travel_date must be a date, YYYY-MM-DD, or empty"
Currency = Annotated[ str , Meta( pattern="^([A-Za-z]{3})?$" , description="ISO 4217 code the amount is in." , extra={ "error": CURRENCY_ERROR } ) ]
TravelDate = Annotated[ str , Meta( pattern=r"^(\d{4}-\d{2}-\d{2})?$" , description="The day the trip is for, YYYY-MM-DD; empty when not known." , extra={ "error": DATE_ERROR } ) ]
Place = Annotated[ str , Meta( max_length=models.PLACE_MAX , description="A place name, or an airport or station code." , extra={ "error": f"a place must be at most {models.PLACE_MAX} characters" } ) ]
Short = Annotated[ str , Meta( max_length=models.TEXT_MAX , extra={ "error": f"must be at most {models.TEXT_MAX} characters" } ) ]
Notes = Annotated[ str , Meta( max_length=models.NOTES_MAX , extra={ "error": f"notes must be at most {models.NOTES_MAX} characters" } ) ]
Amount = Annotated[ float , Meta( ge=0 , le=models.VALUE_MAX , description="The price, in the currency." , extra={ "error": f"amount must be between 0 and {models.VALUE_MAX:g}" } ) ]
Lat = Annotated[ float , Meta( ge=-90 , le=90 , extra={ "error": "lat must be between -90 and 90" } ) ]
Lon = Annotated[ float , Meta( ge=-180 , le=180 , extra={ "error": "lon must be between -180 and 180" } ) ]
TripID = Annotated[ str , Meta( max_length=64 , description="The saved trip this belongs to, from trips_list." ) ]


class Observation( Reply ):
    """One thing seen at a time: a price, how long a trip took, or how late a train ran."""

    api_name: ClassVar[ str ] = "Observation"
    id: str
    kind: Annotated[ str , Meta( description="price, duration or delay." ) ]
    mode: str
    route: Annotated[ str , Meta( description="The route's key: from and to joined by an arrow, such as CMH→MDW or Columbus→Chicago." ) ]
    origin: str
    destination: str
    travel_date: Annotated[ str , Meta( description="The day the trip is for, YYYY-MM-DD, or empty." ) ]
    observed_at: DateTime
    days_ahead: Annotated[ int | None , Meta( description="Days from the day it was seen to the travel date; null without a travel date." ) ]
    value: Annotated[ float , Meta( description="The amount for a price, seconds for a duration, minutes late for a delay (negative: early)." ) ]
    currency: str
    carrier: str
    number: Annotated[ str , Meta( description="Flight or train number." ) ]
    fare_class: str
    source: Annotated[ str , Meta( description="seen (your own sighting), watch, plan, or the service that quoted it." ) ]
    trip_id: str | None
    notes: str
    cached: Annotated[ bool , Meta( description="True when the source's price may be days old." ) ]
    depart_hour: Annotated[ int | None , Meta( description="Hour of departure, UTC, when known." ) ]
    link: Annotated[ str , Meta( description="Where to book or look at it, when the source gave one." ) ]
    lat: float | None
    lon: float | None
    created_at: DateTime
    updated_at: DateTime


def _row( item: models.Observation ) -> Observation:
    return Observation(
        id=item.id , kind=item.kind , mode=item.mode , route=item.route , origin=item.origin , destination=item.destination ,
        travel_date=item.travel_date , observed_at=item.observed_at.isoformat() , days_ahead=item.days_ahead , value=item.value ,
        currency=item.currency , carrier=item.carrier , number=item.number , fare_class=item.fare_class , source=item.source ,
        trip_id=item.trip_id , notes=item.notes , cached=item.cached , depart_hour=item.depart_hour , link=item.link ,
        lat=item.lat , lon=item.lon , created_at=item.created_at.isoformat() , updated_at=item.updated_at.isoformat() ,
    )


class ObservationIDPath( RequestType ):
    """The observation a route under .../observations/{observation_id} acts on."""

    observation_id: Annotated[ str , PATH , Meta( description="The observation's id, from GET /api/observations (observations_list over MCP)." ) ]


def _mine( request: Request , observation_id: str ) -> models.Observation:
    """The signed-in account's own, not deleted; anything else is a 404 that
    does not say whether the id exists."""
    item = models.get_observation( get_store( request ) , observation_id )
    if item is None or item.deleted or item.user_id != actor_from( request ).user.id:
        raise Refused( 404 , NO_SUCH )
    return item


def _mine_seen( request: Request , observation_id: str ) -> models.Observation:
    item = _mine( request , observation_id )
    if item.source != models.SEEN:
        raise Refused( 400 , NOT_YOURS_TO_CHANGE )
    return item


class ListObservations( Page ):
    kind: Annotated[ Kind | Literal[ "" ] , QUERY , Meta( description="Keep this kind: price, duration or delay." ) ] = ""  # type: ignore[valid-type]
    source: Annotated[ str , QUERY , Meta( description="Keep this source, such as seen for the prices you logged yourself, or watch." ) ] = ""
    route: Annotated[ str , QUERY , Meta( description="Keep this route, such as CMH→MDW, in any case." ) ] = ""
    mode: Annotated[ Mode | Literal[ "" ] , QUERY , Meta( description="Keep this kind of ride." ) ] = ""  # type: ignore[valid-type]
    trip_id: Annotated[ str , QUERY , Meta( max_length=64 , description="Keep what was seen for this saved trip." ) ] = ""
    q: Annotated[ str , QUERY , Meta( description="Keep rows whose route, carrier, number or notes contain this, in any case." ) ] = ""
    sort: Annotated[ Literal[ "observed_at" , "travel_date" , "value" , "route" , "mode" , "created_at" ] , QUERY , Meta( description="Field to sort the whole list by. Newest observed_at first when left out." ) ] = ""  # type: ignore[assignment]
    dir: Dir = ""  # type: ignore[assignment]


class ObservationsReply( Paged ):
    observations: list[ Observation ]


@route(
    "GET /api/observations" , summary="List what you saw and what checks recorded" , tag="Prices and history" ,
    description="Your observations, newest first unless sorted, a page at a time: prices you logged (source seen), and what the "
    "checks of watched trips recorded. Filter by kind, source, route, mode, trip_id and q. next is the offset of the following "
    "page, or null on the last one." ,
    mcp="observations_list" , read_only=True ,
)
def list_observations( request: Request , body: ListObservations ) -> ObservationsReply:
    """The caller's observations, over HTTP and as the MCP observations_list tool."""
    rows = [ item for item in models.list_observations( get_store( request ) , actor_from( request ).user.id ) ]
    if body.kind:
        rows = [ row for row in rows if row.kind == body.kind ]
    if body.source:
        rows = [ row for row in rows if row.source == body.source ]
    if body.route:
        rows = [ row for row in rows if models.same_route( row.route , body.route ) ]
    if body.mode:
        rows = [ row for row in rows if row.mode == body.mode ]
    if body.trip_id:
        rows = [ row for row in rows if row.trip_id == body.trip_id ]
    shown = [ _row( row ) for row in rows ]
    page = sorted_page( match_rows( shown , body.q , "route" , "carrier" , "number" , "notes" ) , body.sort , body.dir , body )
    return ObservationsReply( observations=page.pop( "rows" ) , **page )


class LogPrice( RequestType ):
    mode: Annotated[ Mode , Meta( description="The kind of ride, one of the planner's modes (flight, rail, bus, ...)." ) ]
    origin: Annotated[ Place , Meta( min_length=1 , description="Where from: a place name, or an airport or station code." ) ]
    destination: Annotated[ Place , Meta( min_length=1 , description="Where to." ) ]
    amount: Amount
    currency: Currency = ""
    travel_date: TravelDate = ""
    carrier: Short = ""
    number: Annotated[ Short , Meta( description="Flight or train number." ) ] = ""
    fare_class: Short = ""
    notes: Notes = ""
    trip_id: TripID | None = None
    lat: Annotated[ Lat , Meta( description="Where you are, to find the currency when currency is left out." ) ] | None = None
    lon: Lon | None = None


def _refuse( refusal: Exception ) -> Refused:
    return Refused( 409 if isinstance( refusal , models.ObservationLimitError ) else 400 , str( refusal ) )


@route(
    "POST /api/observations" , summary="Log a price you saw" , tag="Prices and history" , errors=( 409 , ) ,
    description="Keeps a price you saw for a route, so the outlook for that route can use it. currency, when left out, is the "
    "usual one where lat and lon are (US dollars without them). At most 50000 observations each (409)." ,
    mcp="observations_add" ,
)
def add_observation( request: Request , body: LogPrice ) -> Observation:
    """Over HTTP and as the MCP observations_add tool."""
    currency = body.currency
    if not currency:
        country = ""
        if body.lat is not None and body.lon is not None:
            try:
                country = country_at( request , body.lat , body.lon )
            except Exception:  # a source that is down must not stop the log
                country = ""
        currency = journey_fares.country( country )[ 0 ] if country else "USD"
    try:
        item = models.create_observation(
            get_store( request ) , actor_from( request ).user.id , "price" , body.mode , body.origin , body.destination , body.amount ,
            currency=currency , travel_date=body.travel_date , carrier=body.carrier , number=body.number , fare_class=body.fare_class ,
            notes=body.notes , trip_id=body.trip_id , lat=body.lat , lon=body.lon ,
        )
    except ( models.BadObservationError , models.ObservationLimitError ) as refusal:
        raise _refuse( refusal ) from None
    audit( request , KIND_ADMIN , "price logged" , { "observation_id": item.id } )
    return _row( item )


class UpdateObservation( ObservationIDPath ):
    mode: Annotated[ Mode , Meta( description="The kind of ride." ) ] | None = None
    origin: Annotated[ Place , Meta( min_length=1 ) ] | None = None
    destination: Annotated[ Place , Meta( min_length=1 ) ] | None = None
    amount: Amount | None = None
    currency: Annotated[ str , Meta( pattern="^[A-Za-z]{3}$" , description="ISO 4217 code the amount is in." , extra={ "error": CURRENCY_ERROR } ) ] | None = None
    travel_date: TravelDate | None = None
    carrier: Short | None = None
    number: Short | None = None
    fare_class: Short | None = None
    notes: Notes | None = None


@route(
    "POST /api/observations/{observation_id}/update" , summary="Change a price you logged" , tag="Prices and history" ,
    description="Changes the fields you give of a price you logged yourself; what is left out stays (an empty travel_date, "
    "carrier, number, fare_class or notes clears it). What a check recorded cannot be changed (400)." ,
    mcp="observations_update" ,
)
def update_observation( request: Request , body: UpdateObservation ) -> Observation:
    """Over HTTP and as the MCP observations_update tool."""
    _mine_seen( request , body.observation_id )
    sent = {
        "mode": body.mode , "origin": body.origin , "destination": body.destination , "value": body.amount , "currency": body.currency ,
        "travel_date": body.travel_date , "carrier": body.carrier , "number": body.number , "fare_class": body.fare_class , "notes": body.notes ,
    }
    try:
        item = models.update_observation( get_store( request ) , body.observation_id , { key: value for key , value in sent.items() if value is not None } )
    except models.BadObservationError as refusal:
        raise _refuse( refusal ) from None
    if item is None:
        raise Refused( 404 , NO_SUCH )
    audit( request , KIND_ADMIN , "price updated" , { "observation_id": item.id } )
    return _row( item )


@route(
    "POST /api/observations/{observation_id}/delete" , summary="Delete a price you logged" ,
    bulk=True ,
    tag="Prices and history" ,
    description="Move a price you logged to the bin. It can be restored for ten minutes; after that it is gone. What a check recorded cannot be deleted (400)." ,
    mcp_note="observations_restore brings it back." ,
    mcp="observations_delete" , destructive=True ,
)
def delete_observation( request: Request , body: ObservationIDPath ) -> OkReply:
    """Over HTTP and as the MCP observations_delete tool."""
    item = _mine_seen( request , body.observation_id )
    if not models.delete_observation( get_store( request ) , item.id , actor_from( request ).user.id ):
        raise Refused( 404 , NO_SUCH )
    audit( request , KIND_ADMIN , "price deleted" , { "observation_id": item.id } )
    return OkReply( ok=True )


@route(
    "POST /api/observations/{observation_id}/restore" , summary="Restore a deleted price" ,
    bulk=True ,
    tag="Prices and history" ,
    description="Bring back a price you deleted, while it is still in the bin." ,
    mcp="observations_restore" ,
)
def restore_observation( request: Request , body: ObservationIDPath ) -> Observation:
    """Over HTTP and as the MCP observations_restore tool."""
    store = get_store( request )
    user = actor_from( request ).user
    existing = models.get_observation( store , body.observation_id )
    if existing is None or existing.user_id != user.id:
        raise Refused( 404 , "it is not there to restore" )
    try:
        item = models.restore_observation( store , body.observation_id , user.id , False )
    except RestoreError as refused:
        raise restore_refusal( refused ) from None
    audit( request , KIND_ADMIN , "price restored" , { "observation_id": item.id } )
    return _row( item )


# --- the outlook -------------------------------------------------------------


class OutlookQuery( RequestType ):
    route: Annotated[ str , QUERY , Meta( description="Required: the route's key, as the observations show it: CMH→MDW, or place names joined by an arrow." ) ] = ""
    mode: Annotated[ Mode | Literal[ "" ] , QUERY , Meta( description="Only this kind of ride; empty for every one." ) ] = ""  # type: ignore[valid-type]
    kind: Annotated[ Kind , QUERY , Meta( description="price (the default), duration or delay." ) ] = "price"
    currency: Annotated[ str , QUERY , Meta( pattern="^([A-Za-z]{3})?$" , description="For prices, the currency to look at; the commonest when empty." , extra={ "error": CURRENCY_ERROR } ) ] = ""


class OutlookLatest( Reply ):
    api_name: ClassVar[ str ] = "OutlookLatest"
    value: float
    observed_at: DateTime
    travel_date: str


class DaysAheadStats( Reply ):
    api_name: ClassVar[ str ] = "OutlookDaysAhead"
    bucket: Annotated[ str , Meta( description="Days from seeing it to the travel date: 0-6, 7-13, 14-27, 28-55 or 56+." ) ]
    count: int
    median: float | None


class WeekdayStats( Reply ):
    api_name: ClassVar[ str ] = "OutlookWeekday"
    weekday: Annotated[ int , Meta( description="Weekday of travel, 0 Monday to 6 Sunday." ) ]
    count: int
    median: float | None


class HourStats( Reply ):
    api_name: ClassVar[ str ] = "OutlookHour"
    hour: Annotated[ int , Meta( description="Hour of departure, UTC." ) ]
    count: int
    median: float | None


class NumberStats( Reply ):
    api_name: ClassVar[ str ] = "OutlookNumber"
    number: str
    count: int
    median: Annotated[ float | None , Meta( description="Median minutes late." ) ]
    late_share: Annotated[ float , Meta( description="The share of runs more than 15 minutes late, 0-1." ) ]


class OutlookReply( Reply ):
    """What the observations of one route add up to."""

    api_name: ClassVar[ str ] = "Outlook"
    route: str
    mode: str
    kind: str
    currency: Annotated[ str , Meta( description="The currency the prices are in; empty for durations and delays." ) ]
    count: int
    typical: Annotated[ float | None , Meta( description="The median: an amount, seconds, or minutes late." ) ]
    low: Annotated[ float | None , Meta( description="The 10th percentile." ) ]
    high: Annotated[ float | None , Meta( description="The 90th percentile." ) ]
    latest: OutlookLatest | None
    by_days_ahead: Annotated[ list[ DaysAheadStats ] , Meta( description="Prices only: median and count by days from seeing it to the travel date." ) ]
    by_weekday: Annotated[ list[ WeekdayStats ] , Meta( description="Prices and durations: median and count by weekday of travel." ) ]
    by_hour: Annotated[ list[ HourStats ] , Meta( description="Durations only: median and count by hour of departure." ) ]
    by_number: Annotated[ list[ NumberStats ] , Meta( description="Delays only: per train number, the median and the share more than 15 minutes late." ) ]
    hint: Annotated[ str , Meta( description="Prices only. good: the latest is below the 25th percentile of its days-ahead bucket (8 or more in it); high: above the 75th; wait: an earlier bucket (fewer days ahead) with 8 or more is cheaper by 5% or more; typical: enough data and none of those; else not_enough_data." ) ]


@route(
    "GET /api/observations/outlook" , summary="What your observations say about a route" , tag="Prices and history" ,
    description="For one route (and ride, when given): how many observations, the typical (median), low and high (10th and "
    "90th percentile) and latest. Prices (kind=price) also come by days ahead and by weekday of travel, with a hint whether the "
    "latest is a good price; durations (kind=duration) by hour of departure and weekday; delays (kind=delay) per train number." ,
    mcp="observations_outlook" , read_only=True ,
)
def observations_outlook( request: Request , body: OutlookQuery ) -> OutlookReply:
    """Over HTTP and as the MCP observations_outlook tool."""
    import msgspec

    if not body.route.strip():
        raise Refused( 400 , "route is required" )
    rows = models.list_observations( get_store( request ) , actor_from( request ).user.id )
    return msgspec.convert( outlook_model.outlook( rows , body.kind , body.route , body.mode , body.currency.upper() ) , OutlookReply )
