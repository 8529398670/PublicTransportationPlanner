"""The data sources of app/live, keyed like the road engines (own and shared
keys, the owner's policy, the Settings cards) but never asked for a route:
their kind is "data", the road code (app/roads/access.py) skips them, and
their fetch is unused. Each has a test( key , timeout ) that makes the
cheapest call that proves the key works and returns a short message.
"""
from __future__ import annotations

from app.roads.providers.base import Ask , Candidate , Engine , Points , ProviderError


def _not_a_road( points: Points , ask: Ask | bool , key: str , url: str , timeout: float ) -> list[ Candidate ]:
    raise ProviderError( "this is a data source, not a routing engine" )


def _get( url: str , params: dict | None , headers: dict | None , timeout: float ):
    from app.journey.geo import SourceError , get_json

    try:
        return get_json( url , params , headers=headers , timeout=timeout , cache=False )
    except SourceError as error:
        raise ProviderError( str( error ) ) from None


def _test_aerodatabox( key: str , timeout: float ) -> str:
    host = "aerodatabox.p.rapidapi.com"
    answer = _get( f"https://{host}/airports/iata/JFK" , None , { "X-RapidAPI-Key": key , "X-RapidAPI-Host": host } , timeout )
    if not isinstance( answer , dict ) or not answer.get( "iata" ):
        raise ProviderError( "unexpected answer" )
    return "answered"


def _test_aviationstack( key: str , timeout: float ) -> str:
    answer = _get( "https://api.aviationstack.com/v1/airlines" , { "access_key": key , "limit": "1" } , None , timeout )
    if isinstance( answer , dict ) and answer.get( "error" ):
        error = answer[ "error" ]
        raise ProviderError( str( error.get( "message" ) if isinstance( error , dict ) else error )[ :200 ] )
    return "answered"


def _test_travelpayouts( key: str , timeout: float ) -> str:
    answer = _get( "https://api.travelpayouts.com/aviasales/v3/prices_for_dates" ,
                   { "origin": "JFK" , "destination": "LAX" , "one_way": "true" , "limit": "1" , "currency": "usd" } , { "X-Access-Token": key } , timeout )
    if isinstance( answer , dict ) and answer.get( "success" ) is False:
        raise ProviderError( str( answer.get( "error" ) or "refused" )[ :200 ] )
    return "answered"


def _test_serpapi( key: str , timeout: float ) -> str:
    # The account page is free: it does not spend a search.
    answer = _get( "https://serpapi.com/account" , { "api_key": key } , None , timeout )
    if not isinstance( answer , dict ) or answer.get( "error" ):
        raise ProviderError( str( ( answer or {} ).get( "error" ) if isinstance( answer , dict ) else "unexpected answer" )[ :200 ] )
    left = answer.get( "total_searches_left" )
    return f"answered, {left} searches left" if isinstance( left , int ) else "answered"


def _test_parsebot( key: str , timeout: float ) -> str:
    from app.live.prices import PARSEBOT_BASE

    _get( f"{PARSEBOT_BASE}/get_stations" , None , { "X-API-Key": key } , timeout )
    return "answered"


ENGINES: tuple[ Engine , ... ] = (
    Engine( id="aerodatabox" , name="AeroDataBox (flight schedules)" , needs_key=True , url_key="" ,
            signup_url="https://rapidapi.com/aedbx-aedbx/api/aerodatabox" ,
            free_tier="Flight schedules and status. Free plan on RapidAPI (a few hundred calls a month)." , backroads="" ,
            fetch=_not_a_road , kind="data" , test=_test_aerodatabox ) ,
    Engine( id="aviationstack" , name="Aviationstack (flights)" , needs_key=True , url_key="" ,
            signup_url="https://aviationstack.com/signup/free" ,
            free_tier="Flight schedules and status, used when there is no AeroDataBox key. Free plan: 100 calls a month." , backroads="" ,
            fetch=_not_a_road , kind="data" , test=_test_aviationstack ) ,
    Engine( id="travelpayouts" , name="Travelpayouts (flight prices)" , needs_key=True , url_key="" ,
            signup_url="https://www.travelpayouts.com/programs/100/tools/api" ,
            free_tier="Cheapest flight prices found by Aviasales users. Free." , backroads="" ,
            fetch=_not_a_road , kind="data" , test=_test_travelpayouts ) ,
    Engine( id="serpapi" , name="SerpApi (Google Flights)" , needs_key=True , url_key="" ,
            signup_url="https://serpapi.com/users/sign_up" ,
            free_tier="Live Google Flights prices and price insights. Free plan: 250 searches a month." , backroads="" ,
            fetch=_not_a_road , kind="data" , test=_test_serpapi ) ,
    Engine( id="parsebot" , name="Parse.bot (Amtrak fares)" , needs_key=True , url_key="" ,
            signup_url="https://www.parse.bot/marketplace/bab91953-1b15-4b51-948f-cab3a006ca2f/amtrak-com-api" ,
            free_tier="Amtrak fares through a third-party wrapper. Free key on signup." , backroads="" ,
            fetch=_not_a_road , kind="data" , test=_test_parsebot ) ,
)
