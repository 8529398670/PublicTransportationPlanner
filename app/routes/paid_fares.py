"""What I paid: a log of the fares a person really paid (app/models/paid_fares.py)
and what it says about the fares of a country: medians, a suggested rate in
the shape of the Fares screen, and the history of what was paid. Everyone has
their own, and someone else's answers 404. Deleting is soft and restore undoes
it.
"""
from __future__ import annotations

import statistics
from datetime import date
from typing import Annotated , ClassVar , Literal

import msgspec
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
from app.models import paid_fares as models
from app.routes.admin import OkReply
from app.routes.fares import FareRate
from app.routes.helpers import DateTime , Dir , Page , Paged , Refused , get_store , match_rows , restore_refusal , sorted_page
from app.routes.logs import audit

NO_SUCH_FARE = "no such paid fare"
Mode = Literal[ tuple( MODES ) ]  # type: ignore[valid-type]
COUNTRY_ERROR = "country must be a 2-letter ISO 3166 code, or empty"
CURRENCY_ERROR = "currency must be a 3-letter code, or empty"
AMOUNT_ERROR = f"amount must be between 0 and {models.AMOUNT_MAX:g}"
DATE_ERROR = "paid_on must be a date, YYYY-MM-DD"
FIELDS = ( "mode" , "amount" , "country" , "currency" , "cash" , "paid_on" , "origin" , "destination" , "meters" , "minutes" , "notes" , "trip_id" )
PLACE_ERROR = f"a place name must be at most {models.PLACE_MAX} characters"
NOTES_ERROR = f"notes must be at most {models.NOTES_MAX} characters"
Country = Annotated[ str , Meta( pattern="^([A-Za-z]{2})?$" , description="ISO 3166 alpha-2 country code, such as TH; empty when not known." , extra={ "error": COUNTRY_ERROR } ) ]
Currency = Annotated[ str , Meta( pattern="^([A-Za-z]{3})?$" , description="ISO 4217 code the amount is in." , extra={ "error": CURRENCY_ERROR } ) ]
Amount = Annotated[ float , Meta( ge=0 , le=models.AMOUNT_MAX , description="What was paid, in the currency." , extra={ "error": AMOUNT_ERROR } ) ]
PaidOn = Annotated[ str , Meta( pattern=r"^(\d{4}-\d{2}-\d{2})?$" , description="The day it was paid, YYYY-MM-DD." , extra={ "error": DATE_ERROR } ) ]
Place = Annotated[ str , Meta( max_length=models.PLACE_MAX , extra={ "error": PLACE_ERROR } ) ]
Notes = Annotated[ str , Meta( max_length=models.NOTES_MAX , extra={ "error": NOTES_ERROR } ) ]
Meters = Annotated[ float , Meta( ge=0 , le=models.METERS_MAX , description="How far the ride went, in meters." , extra={ "error": "meters must be 0 or more" } ) ]
Minutes = Annotated[ float , Meta( gt=0 , le=models.MINUTES_MAX , description="How long the ride took, in minutes." , extra={ "error": "minutes must be more than 0" } ) ]
Lat = Annotated[ float , Meta( ge=-90 , le=90 , extra={ "error": "lat must be between -90 and 90" } ) ]
Lon = Annotated[ float , Meta( ge=-180 , le=180 , extra={ "error": "lon must be between -180 and 180" } ) ]
TripID = Annotated[ str , Meta( max_length=64 , description="The saved trip this was part of, from trips_list." ) ]


class PaidFare( Reply ):
    """One fare you paid."""

    api_name: ClassVar[ str ] = "PaidFare"
    id: str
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
    created_at: DateTime
    updated_at: DateTime


def _row( fare: models.PaidFare ) -> PaidFare:
    return PaidFare(
        id=fare.id , mode=fare.mode , country=fare.country , currency=fare.currency , amount=fare.amount , cash=fare.cash ,
        paid_on=fare.paid_on , origin=fare.origin , destination=fare.destination , meters=fare.meters , minutes=fare.minutes ,
        notes=fare.notes , trip_id=fare.trip_id , created_at=fare.created_at.isoformat() , updated_at=fare.updated_at.isoformat() ,
    )


class FareIDPath( RequestType ):
    """The paid fare a route under .../paid-fares/{fare_id} acts on."""

    fare_id: Annotated[ str , PATH , Meta( description="The paid fare's id, from GET /api/paid-fares (paid_fares_list over MCP)." ) ]


def _mine( request: Request , fare_id: str ) -> models.PaidFare:
    """The signed-in account's own, not deleted; anything else is a 404 that
    does not say whether the id exists."""
    fare = models.get_paid_fare( get_store( request ) , fare_id )
    if fare is None or fare.deleted or fare.user_id != actor_from( request ).user.id:
        raise Refused( 404 , NO_SUCH_FARE )
    return fare


class ListPaidFares( Page ):
    country: Annotated[ str , QUERY , Meta( pattern="^([A-Za-z]{2})?$" , description="Keep the fares paid in this country." , extra={ "error": COUNTRY_ERROR } ) ] = ""
    mode: Annotated[ Literal[ tuple( MODES ) ] | Literal[ "" ] , QUERY , Meta( description="Keep the fares paid for this kind of ride." ) ] = ""  # type: ignore[valid-type]
    q: Annotated[ str , QUERY , Meta( description="Keep fares whose from, to or notes contain this, in any case." ) ] = ""
    sort: Annotated[ Literal[ "paid_on" , "amount" , "mode" , "country" , "origin" , "destination" , "created_at" ] , QUERY , Meta( description="Field to sort the whole list by. Newest paid_on first when left out." ) ] = ""  # type: ignore[assignment]
    dir: Dir = ""  # type: ignore[assignment]


class PaidFaresReply( Paged ):
    paid_fares: list[ PaidFare ]


@route(
    "GET /api/paid-fares" , summary="List the fares you paid" , tag="Paid fares" ,
    description="The fares you logged as paid, newest paid_on first unless sorted, a page at a time. Filter by country, "
    "mode, and q (matches from, to and notes). next is the offset of the following page, or null on the last one." ,
    mcp="paid_fares_list" , read_only=True ,
)
def list_paid_fares( request: Request , body: ListPaidFares ) -> PaidFaresReply:
    """The caller's paid fares, over HTTP and as the MCP paid_fares_list tool."""
    rows = [ _row( fare ) for fare in models.list_paid_fares( get_store( request ) , actor_from( request ).user.id ) ]
    if body.country:
        rows = [ row for row in rows if row.country == body.country.upper() ]
    if body.mode:
        rows = [ row for row in rows if row.mode == body.mode ]
    page = sorted_page( match_rows( rows , body.q , "origin" , "destination" , "notes" ) , body.sort , body.dir , body )
    return PaidFaresReply( paid_fares=page.pop( "rows" ) , **page )


class CreatePaidFare( RequestType ):
    mode: Annotated[ Mode , Meta( description="The kind of ride, one of the planner's modes (taxi, rideshare, tuk_tuk, bus, ...)." ) ]
    amount: Amount
    country: Country = ""
    currency: Currency = ""
    cash: Annotated[ bool , Meta( description="Whether it was paid in cash." ) ] = False
    paid_on: PaidOn = ""
    origin: Place = ""
    destination: Place = ""
    meters: Meters | None = None
    minutes: Minutes | None = None
    notes: Notes = ""
    trip_id: TripID | None = None
    lat: Annotated[ Lat , Meta( description="Where it was paid, to find the country when country is left out." ) ] | None = None
    lon: Lon | None = None


def _refuse( refusal: Exception ) -> Refused:
    return Refused( 409 if isinstance( refusal , models.PaidFareLimitError ) else 400 , str( refusal ) )


@route(
    "POST /api/paid-fares" , summary="Log a fare you paid" , tag="Paid fares" , errors=( 409 , ) ,
    description="Adds a fare you paid. country may be left out when lat and lon say where it was; currency, when left out, "
    "is the usual one of the country (US dollars when there is no country). paid_on is today (UTC) when left out. At most "
    "5000 each (409)." ,
    mcp="paid_fares_add" ,
)
def add_paid_fare( request: Request , body: CreatePaidFare ) -> PaidFare:
    """Over HTTP and as the MCP paid_fares_add tool."""
    country = body.country.strip().upper()
    if not country and body.lat is not None and body.lon is not None:
        try:
            country = country_at( request , body.lat , body.lon )
        except Exception:  # a source that is down must not stop the log
            country = ""
    currency = body.currency or ( journey_fares.country( country )[ 0 ] if country else "USD" )
    try:
        fare = models.create_paid_fare(
            get_store( request ) , actor_from( request ).user.id , body.mode , country , currency , body.amount , body.cash ,
            body.paid_on or date.today().isoformat() , body.origin , body.destination , body.meters , body.minutes , body.notes , body.trip_id ,
        )
    except ( models.BadPaidFareError , models.PaidFareLimitError ) as refusal:
        raise _refuse( refusal ) from None
    audit( request , KIND_ADMIN , "paid fare logged" , { "fare_id": fare.id } )
    return _row( fare )


class UpdatePaidFare( FareIDPath ):
    mode: Annotated[ Mode , Meta( description="The kind of ride." ) ] | None = None
    amount: Amount | None = None
    country: Country | None = None
    currency: Annotated[ str , Meta( pattern="^[A-Za-z]{3}$" , description="ISO 4217 code the amount is in." , extra={ "error": "currency must be a 3-letter code" } ) ] | None = None
    cash: bool | None = None
    paid_on: Annotated[ str , Meta( pattern=r"^\d{4}-\d{2}-\d{2}$" , description="The day it was paid, YYYY-MM-DD." , extra={ "error": DATE_ERROR } ) ] | None = None
    origin: Place | None = None
    destination: Place | None = None
    meters: Meters | None = None
    minutes: Minutes | None = None
    notes: Notes | None = None
    trip_id: TripID | None = None


@route(
    "POST /api/paid-fares/{fare_id}/update" , summary="Change a paid fare" , tag="Paid fares" ,
    description="Changes the fields you give of one of your paid fares; what is left out stays (an empty country or "
    "trip_id clears it; meters and minutes cannot be cleared, only changed)." ,
    mcp="paid_fares_update" ,
)
def update_paid_fare( request: Request , body: UpdatePaidFare ) -> PaidFare:
    """Over HTTP and as the MCP paid_fares_update tool."""
    _mine( request , body.fare_id )
    sent = { key: getattr( body , key ) for key in FIELDS if getattr( body , key ) is not None }
    try:
        fare = models.update_paid_fare( get_store( request ) , body.fare_id , sent )
    except models.BadPaidFareError as refusal:
        raise _refuse( refusal ) from None
    if fare is None:
        raise Refused( 404 , NO_SUCH_FARE )
    audit( request , KIND_ADMIN , "paid fare updated" , { "fare_id": fare.id } )
    return _row( fare )


@route(
    "POST /api/paid-fares/{fare_id}/delete" , summary="Delete a paid fare" ,
    bulk=True ,
    tag="Paid fares" ,
    description="Move one of your paid fares to the bin. It can be restored for ten minutes; after that it is gone." ,
    mcp_note="paid_fares_restore brings it back." ,
    mcp="paid_fares_delete" , destructive=True ,
)
def delete_paid_fare( request: Request , body: FareIDPath ) -> OkReply:
    """Over HTTP and as the MCP paid_fares_delete tool."""
    fare = _mine( request , body.fare_id )
    if not models.delete_paid_fare( get_store( request ) , fare.id , actor_from( request ).user.id ):
        raise Refused( 404 , NO_SUCH_FARE )
    audit( request , KIND_ADMIN , "paid fare deleted" , { "fare_id": fare.id } )
    return OkReply( ok=True )


@route(
    "POST /api/paid-fares/{fare_id}/restore" , summary="Restore a deleted paid fare" ,
    bulk=True ,
    tag="Paid fares" ,
    description="Bring back a paid fare you deleted, while it is still in the bin." ,
    mcp="paid_fares_restore" ,
)
def restore_paid_fare( request: Request , body: FareIDPath ) -> PaidFare:
    """Over HTTP and as the MCP paid_fares_restore tool."""
    store = get_store( request )
    user = actor_from( request ).user
    existing = models.get_paid_fare( store , body.fare_id )
    if existing is None or existing.user_id != user.id:
        raise Refused( 404 , "it is not there to restore" )
    try:
        fare = models.restore_paid_fare( store , body.fare_id , user.id , False )
    except RestoreError as refused:
        raise restore_refusal( refused ) from None
    audit( request , KIND_ADMIN , "paid fare restored" , { "fare_id": fare.id } )
    return _row( fare )


# --- the summary -------------------------------------------------------------


class SummaryQuery( RequestType ):
    country: Annotated[ str , QUERY , Meta( pattern="^([A-Za-z]{2})?$" , description="ISO 3166 alpha-2 country code; empty for every country." , extra={ "error": COUNTRY_ERROR } ) ] = ""


class HistoryPoint( Reply ):
    """One fare in a history."""

    api_name: ClassVar[ str ] = "PaidFareHistoryPoint"
    paid_on: str
    amount: float
    per_km: Annotated[ float | None , Meta( description="Per kilometre, when the distance was 500 m or more." ) ]


class FareSummary( Reply ):
    """What you paid for one kind of ride in one currency."""

    api_name: ClassVar[ str ] = "PaidFareSummary"
    mode: str
    currency: str
    count: int
    median_amount: float
    median_per_km: Annotated[ float | None , Meta( description="Median of amount per kilometre over the fares that went 500 m or more." ) ]
    median_per_min: Annotated[ float | None , Meta( description="Median of amount per minute over the fares with minutes." ) ]
    distance_count: Annotated[ int , Meta( description="How many fares have a distance of 500 m or more." ) ]
    first_paid_on: str
    last_paid_on: str
    rate: Annotated[ FareRate , Meta( description="A suggested rate in the shape of the Fares screen. With 3 or more fares that have a distance, a least-squares fit of base + per_km x km; fewer, no base and the median per km. per_min is 0; minimum is the smallest paid." ) ]
    history: Annotated[ list[ HistoryPoint ] , Meta( description="What was paid, oldest first, at most 200 (the latest)." ) ]


class SummaryReply( Reply ):
    country: str
    summaries: list[ FareSummary ]


def _round( value: float | None ) -> float | None:
    return None if value is None else round( value , 4 )


def _summarise( mode: str , currency: str , fares: list[ models.PaidFare ] ) -> FareSummary:
    ordered = sorted( fares , key=lambda fare: ( fare.paid_on , fare.created_at ) )
    km_values = [ value for value in ( models.per_km( fare ) for fare in ordered ) if value is not None ]
    min_values = [ fare.amount / fare.minutes for fare in ordered if fare.minutes ]
    rate = models.suggest_rate( ordered )
    return FareSummary(
        mode=mode , currency=currency , count=len( ordered ) , median_amount=round( statistics.median( fare.amount for fare in ordered ) , 4 ) ,
        median_per_km=_round( models.median( km_values ) ) , median_per_min=_round( models.median( min_values ) ) ,
        distance_count=len( km_values ) , first_paid_on=ordered[ 0 ].paid_on , last_paid_on=ordered[ -1 ].paid_on ,
        rate=FareRate( **rate ) ,
        history=[ HistoryPoint( paid_on=fare.paid_on , amount=fare.amount , per_km=_round( models.per_km( fare ) ) ) for fare in ordered[ -models.HISTORY_MAX: ] ] ,
    )


@route(
    "GET /api/paid-fares/summary" , summary="What your paid fares add up to" , tag="Paid fares" ,
    description="For one country (or every country when empty), per kind of ride and currency: how many fares, the median "
    "amount, median per km (fares of 500 m or more) and per minute, the first and last day, a suggested rate in the shape of "
    "fares_set (to compare with the defaults), and the history of what was paid, oldest first, at most 200 points." ,
    mcp="paid_fares_summary" , read_only=True ,
)
def paid_fares_summary( request: Request , body: SummaryQuery ) -> SummaryReply:
    """Over HTTP and as the MCP paid_fares_summary tool."""
    code = body.country.upper()
    groups: dict[ tuple[ str , str ] , list[ models.PaidFare ] ] = {}
    for fare in models.list_paid_fares( get_store( request ) , actor_from( request ).user.id ):
        if not code or fare.country == code:
            groups.setdefault( ( fare.mode , fare.currency ) , [] ).append( fare )
    return SummaryReply( country=code , summaries=[ _summarise( mode , currency , groups[ ( mode , currency ) ] ) for mode , currency in sorted( groups ) ] )
