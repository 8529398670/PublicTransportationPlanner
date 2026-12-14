"""Fares & rides: what the planner assumes a taxi, rideshare, tuk-tuk and the
like cost, country by country. The defaults are in app/journey/fares.py;
here a person replaces any of them for themselves, and an admin for everyone
in the instance (app/models/fares.py). A person's own win over the shared ones,
per country and per mode, and the planner reads both on every plan.
"""
from __future__ import annotations

from typing import Annotated , ClassVar , Literal

import msgspec
from msgspec import Meta
from starlette.requests import Request

from app.apidocs import ADMIN , PATH , QUERY , Reply , route
from app.apidocs import Request as RequestType
from app.core.logs import KIND_ADMIN
from app.core.security import actor_from
from app.journey import fares
from app.models import fares as models
from app.routes.admin import OkReply
from app.routes.helpers import DateTime , Page , Paged , Refused , cut_page , get_store
from app.routes.logs import audit

Mode = Literal[ models.MODES ]  # type: ignore[valid-type]
COUNTRY_ERROR = "country must be a 2-letter ISO 3166 code"
CURRENCY_ERROR = "currency must be a 3-letter code"
AMOUNT_ERROR = f"every rate must be between 0 and {models.AMOUNT_MAX:g}"
Amount = Annotated[ float , Meta( ge=0 , le=models.AMOUNT_MAX , extra={ "error": AMOUNT_ERROR } ) ]


class FareRate( Reply ):
    """What one kind of ride costs: a flag fall plus per kilometre and per minute, never less than the minimum."""

    api_name: ClassVar[ str ] = "FareRate"
    base: float
    per_km: float
    per_min: float
    minimum: float


class FareOverride( Reply ):
    """A country's fares that replace the defaults."""

    api_name: ClassVar[ str ] = "FareOverride"
    country: str
    currency: str
    rates: Annotated[ dict[ str , FareRate ] , Meta( description="By mode (taxi, rideshare, tuk_tuk, moto_taxi, shared_taxi, rental_car, other, boat, scooter); only those replaced." ) ]
    updated_at: DateTime


def _override( entry: dict ) -> FareOverride:
    return msgspec.convert( entry , FareOverride )


class FareRateIn( RequestType ):
    base: Amount = 0.0
    per_km: Amount = 0.0
    per_min: Amount = 0.0
    minimum: Amount = 0.0


class CountryPath( RequestType ):
    country: Annotated[ str , PATH , Meta( pattern="^[A-Za-z]{2}$" , description="ISO 3166 alpha-2 country code, such as TH." , extra={ "error": COUNTRY_ERROR } ) ]


class SetFare( CountryPath ):
    currency: Annotated[ str , Meta( pattern="^[A-Za-z]{3}$" , description="ISO 4217 code the amounts are in." , extra={ "error": CURRENCY_ERROR } ) ]
    rates: Annotated[ dict[ Mode , FareRateIn ] , Meta( description="The modes to replace; any left out keep the default (or the shared fare)." ) ]


class Defaults( RequestType ):
    country: Annotated[ str , QUERY , Meta( pattern="^([A-Za-z]{2})?$" , description="ISO 3166 alpha-2 country code, such as TH. Required." , extra={ "error": COUNTRY_ERROR } ) ] = ""


class DefaultsReply( Reply ):
    country: str
    known: Annotated[ bool , Meta( description="False when the country has no table of its own and gets its price tier's." ) ]
    currency: str
    rates: Annotated[ dict[ str , FareRate ] , Meta( description="The default rates by mode; a mode left out has none (it is priced like a taxi or not at all)." ) ]
    apps: Annotated[ list[ str ] , Meta( description="Rideshare apps that work there." ) ]
    hail: Annotated[ list[ str ] , Meta( description="Informal rides common there." ) ]
    shared: Annotated[ FareOverride | None , Meta( description="The fares an admin set for everyone, if any." ) ]
    mine: Annotated[ FareOverride | None , Meta( description="Your own fares for it, if any." ) ]


@route(
    "GET /api/fares/defaults" , summary="Default fares for a country" , tag="Fares" ,
    description="The fares the planner assumes in a country before anyone replaces them (currency and a rate per mode), "
    "with the shared fares an admin set for it and your own, when there are any." ,
    mcp="fares_defaults" , read_only=True ,
)
def fare_defaults( request: Request , body: Defaults ) -> DefaultsReply:
    """Over HTTP and as the MCP fares_defaults tool."""
    if not body.country:
        raise Refused( 400 , COUNTRY_ERROR )
    code = body.country.upper()
    currency , rates , apps , hail = fares.country( code )
    store = get_store( request )
    shared = models.get_override( store , None , code )
    mine = models.get_override( store , actor_from( request ).user.id , code )
    return DefaultsReply(
        country=code , known=code in fares.COUNTRIES , currency=currency ,
        rates={ mode: FareRate( base=rate.base , per_km=rate.per_km , per_min=rate.per_min , minimum=rate.minimum )
                for mode , rate in rates.items() if mode in models.MODES } ,
        apps=list( apps ) , hail=list( hail ) ,
        shared=None if shared is None else _override( shared ) , mine=None if mine is None else _override( mine ) ,
    )


class FareCountry( Reply ):
    """A country with a default fare table of its own."""

    api_name: ClassVar[ str ] = "FareCountry"
    country: str
    currency: str


class FareCountriesReply( Paged ):
    countries: list[ FareCountry ]


@route(
    "GET /api/fares/countries" , summary="Countries with default fares" , tag="Fares" ,
    description="The countries that have a default fare table of their own, by code, with their currency. Any other "
    "country gets its price tier's table in US dollars (fares_defaults tells which)." ,
    mcp="fares_countries" , read_only=True ,
)
def fare_countries( request: Request , body: Page ) -> FareCountriesReply:
    """Over HTTP and as the MCP fares_countries tool."""
    rows = [ FareCountry( country=code , currency=fares.COUNTRIES[ code ].currency ) for code in sorted( fares.COUNTRIES ) ]
    page = cut_page( rows , body )
    return FareCountriesReply( countries=page.pop( "rows" ) , **page )


class FaresReply( Paged ):
    fares: list[ FareOverride ]


@route(
    "GET /api/fares" , summary="List your fare overrides" , tag="Fares" ,
    description="The countries whose fares you replaced, a page at a time, by country code. next is the offset of the "
    "following page, or null on the last one." ,
    mcp="fares_list" , read_only=True ,
)
def list_my_fares( request: Request , body: Page ) -> FaresReply:
    """Over HTTP and as the MCP fares_list tool."""
    page = cut_page( [ _override( entry ) for entry in models.list_overrides( get_store( request ) , actor_from( request ).user.id ) ] , body )
    return FaresReply( fares=page.pop( "rows" ) , **page )


def _set( request: Request , body: SetFare , user_id: int | None ) -> FareOverride:
    rates = { mode: msgspec.structs.asdict( rate ) for mode , rate in body.rates.items() }
    try:
        entry = models.set_override( get_store( request ) , user_id , body.country , body.currency , rates )
    except models.BadFareError as refusal:
        raise Refused( 400 , str( refusal ) ) from None
    except models.FareLimitError as refusal:
        raise Refused( 409 , str( refusal ) ) from None
    audit( request , KIND_ADMIN , "fares set" if user_id is not None else "shared fares set" , { "country": entry[ "country" ] } )
    return _override( entry )


def _delete( request: Request , country: str , user_id: int | None ) -> OkReply:
    try:
        removed = models.delete_override( get_store( request ) , user_id , country )
    except models.BadFareError as refusal:
        raise Refused( 400 , str( refusal ) ) from None
    if not removed:
        raise Refused( 404 , "there is no override for that country" )
    audit( request , KIND_ADMIN , "fares reset" if user_id is not None else "shared fares reset" , { "country": country.upper() } )
    return OkReply( ok=True )


@route(
    "POST /api/fares/{country}/set" , summary="Set your fares for a country" , tag="Fares" , errors=( 409 , ) ,
    description="Replaces your fares for one country: a currency and a rate for each mode you give (base, per_km, per_min, "
    "minimum, all in that currency). Modes you leave out keep the shared fare or the default. Whatever you had set for "
    "that country is replaced as a whole." ,
    mcp="fares_set" ,
)
def set_my_fares( request: Request , body: SetFare ) -> FareOverride:
    """Over HTTP and as the MCP fares_set tool."""
    return _set( request , body , actor_from( request ).user.id )


@route(
    "POST /api/fares/{country}/delete" , summary="Reset your fares for a country" , tag="Fares" ,
    description="Drops your fares for one country, so the shared fares and the defaults apply again. 404 when you had none." ,
    mcp_note="fares_set puts them back." ,
    mcp="fares_delete" , destructive=True ,
)
def delete_my_fares( request: Request , body: CountryPath ) -> OkReply:
    """Over HTTP and as the MCP fares_delete tool."""
    return _delete( request , body.country , actor_from( request ).user.id )


@route(
    "GET /api/admin/fares" , summary="List the shared fares" , tag="Fares" , role=ADMIN ,
    description="The countries whose fares an admin replaced for everyone in the instance, a page at a time, by country code." ,
    mcp="admin_fares_list" , read_only=True ,
)
def list_shared_fares( request: Request , body: Page ) -> FaresReply:
    """Over HTTP and as the MCP admin_fares_list tool."""
    page = cut_page( [ _override( entry ) for entry in models.list_overrides( get_store( request ) , None ) ] , body )
    return FaresReply( fares=page.pop( "rows" ) , **page )


@route(
    "POST /api/admin/fares/{country}/set" , summary="Set the shared fares for a country" , tag="Fares" , role=ADMIN , errors=( 409 , ) ,
    description="Replaces the fares everyone in the instance gets for one country (a person's own fares still win, per mode). "
    "Whatever was shared for that country is replaced as a whole." ,
    mcp="admin_fares_set" ,
)
def set_shared_fares( request: Request , body: SetFare ) -> FareOverride:
    """Over HTTP and as the MCP admin_fares_set tool."""
    return _set( request , body , None )


@route(
    "POST /api/admin/fares/{country}/delete" , summary="Reset the shared fares for a country" , tag="Fares" , role=ADMIN ,
    description="Drops the shared fares for one country, so the defaults apply again to everyone without their own. 404 when there were none." ,
    mcp_note="admin_fares_set puts them back." ,
    mcp="admin_fares_delete" , destructive=True ,
)
def delete_shared_fares( request: Request , body: CountryPath ) -> OkReply:
    """Over HTTP and as the MCP admin_fares_delete tool."""
    return _delete( request , body.country , None )
