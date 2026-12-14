"""Prices. Flights: Travelpayouts / Aviasales Data API (cached, up to a few
days old) and SerpApi Google Flights (live, one request a call). Amtrak fares:
Parse.bot's "amtrak.com API" (unofficial; its request and answer shapes are not
published, so the parsing is defensive).
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime , timezone
from typing import Any

from app.journey.geo import SourceError , get_json
from app.live.types import PriceQuote

TRAVELPAYOUTS_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
AVIASALES = "https://www.aviasales.com"
SERPAPI_URL = "https://serpapi.com/search"
PARSEBOT_BASE = "https://api.parse.bot/scraper/bab91953-1b15-4b51-948f-cab3a006ca2f"
CURRENCY = "USD"

_IATA = re.compile( r"^[A-Za-z0-9]{3}$" )
_DATE = re.compile( r"^\d{4}-\d\d(-\d\d)?$" )


def _dict( value: Any ) -> dict:
    return value if isinstance( value , dict ) else {}


def _num( value: Any ) -> float | None:
    if isinstance( value , bool ):
        return None
    if isinstance( value , ( int , float ) ):
        return float( value )
    if isinstance( value , str ):
        match = re.search( r"\d[\d,]*\.?\d*" , value )
        if match:
            try:
                return float( match.group( 0 ).replace( "," , "" ) )
            except ValueError:
                return None
    return None


# --- Travelpayouts ----------------------------------------------------------------------


def parse_travelpayouts( answer: Any , origin: str , destination: str ) -> list[ PriceQuote ]:
    answer = _dict( answer )
    currency = str( answer.get( "currency" ) or CURRENCY ).upper()
    out = []
    for item in answer.get( "data" ) or []:
        item = _dict( item )
        amount = _num( item.get( "price" ) )
        if amount is None:
            continue
        link = str( item.get( "link" ) or "" )
        out.append( PriceQuote(
            amount=amount , currency=currency , origin=str( item.get( "origin_airport" ) or item.get( "origin" ) or origin ) ,
            destination=str( item.get( "destination_airport" ) or item.get( "destination" ) or destination ) ,
            depart=str( item.get( "departure_at" ) or "" ) , mode="flight" , carrier=str( item.get( "airline" ) or "" ) ,
            number=f"{item.get( 'airline' ) or ''}{item.get( 'flight_number' ) or ''}" , link=AVIASALES + link if link.startswith( "/" ) else link ,
            found_at=str( item.get( "found_at" ) or "" ) , cached=True , source="travelpayouts" ,
        ) )
    return out


def _travelpayouts( origin: str , destination: str , depart: str , token: str ) -> list[ PriceQuote ]:
    answer = get_json( TRAVELPAYOUTS_URL , {
        "origin": origin , "destination": destination , "departure_at": depart , "one_way": "true" ,
        "sorting": "price" , "limit": "10" , "currency": CURRENCY.lower() , "unique": "false" } , headers={ "X-Access-Token": token } )
    if _dict( answer ).get( "success" ) is False:
        raise SourceError( "Travelpayouts: " + str( _dict( answer ).get( "error" ) or "refused" )[ :200 ] )
    return parse_travelpayouts( answer , origin , destination )


# --- SerpApi Google Flights ---------------------------------------------------------------


def parse_serpapi( answer: Any , origin: str , destination: str , depart: str ) -> list[ PriceQuote ]:
    answer = _dict( answer )
    insights = _dict( answer.get( "price_insights" ) )
    span = insights.get( "typical_price_range" )
    low = _num( span[ 0 ] ) if isinstance( span , list ) and len( span ) > 0 else None
    high = _num( span[ 1 ] ) if isinstance( span , list ) and len( span ) > 1 else None
    level = str( insights.get( "price_level" ) or "" ).lower()
    link = str( _dict( answer.get( "search_metadata" ) ).get( "google_flights_url" ) or "" )
    seen = datetime.now( timezone.utc ).isoformat( timespec="seconds" )
    out = []
    for item in list( answer.get( "best_flights" ) or [] ) + list( answer.get( "other_flights" ) or [] ):
        item = _dict( item )
        amount = _num( item.get( "price" ) )
        segments = [ _dict( s ) for s in item.get( "flights" ) or [] ]
        if amount is None or not segments:
            continue
        first = segments[ 0 ]
        time = str( _dict( first.get( "departure_airport" ) ).get( "time" ) or "" )
        out.append( PriceQuote(
            amount=amount , currency=CURRENCY , origin=origin , destination=destination ,
            depart=time.replace( " " , "T" , 1 ) if time else depart , mode="flight" , carrier=str( first.get( "airline" ) or "" ) ,
            number=str( first.get( "flight_number" ) or "" ).replace( " " , "" ) , fare_class=str( first.get( "travel_class" ) or "" ) ,
            link=link , found_at=seen , cached=False , typical_low=low , typical_high=high , level=level , source="serpapi" ,
        ) )
    return out


# SerpApi's free plan has 250 searches a month, so its answers are kept for
# hours, and it rests when few searches are left (asking how many is free).
SERPAPI_CACHE_SECONDS = 6 * 3600
SERPAPI_KEEP = 25
_serpapi_cache: dict[ tuple , tuple[ float , list[ PriceQuote ] ] ] = {}
_serpapi_lock = threading.Lock()


def serpapi_searches_left( key: str ) -> int | None:
    """Searches left this month, from SerpApi's account page (not a search;
    cached 15 minutes by get_json). None when it cannot be told."""
    try:
        account = get_json( "https://serpapi.com/account" , { "api_key": key } , timeout=10 )
    except SourceError:
        return None
    if not isinstance( account , dict ):
        return None
    left = account.get( "total_searches_left" , account.get( "plan_searches_left" ) )
    return int( left ) if isinstance( left , ( int , float ) ) else None


def _serpapi( origin: str , destination: str , depart: str , key: str ) -> list[ PriceQuote ]:
    marker = ( origin , destination , depart )
    with _serpapi_lock:
        hit = _serpapi_cache.get( marker )
    if hit and time.time() - hit[ 0 ] < SERPAPI_CACHE_SECONDS:
        return hit[ 1 ]
    left = serpapi_searches_left( key )
    if left is not None and left < SERPAPI_KEEP:
        raise SourceError( f"SerpApi has {left} searches left this month, so it is resting (keeps {SERPAPI_KEEP} in reserve)" )
    found = _serpapi_search( origin , destination , depart , key )
    with _serpapi_lock:
        _serpapi_cache[ marker ] = ( time.time() , found )
        while len( _serpapi_cache ) > 500:
            _serpapi_cache.pop( next( iter( _serpapi_cache ) ) )
    return found


def _serpapi_search( origin: str , destination: str , depart: str , key: str ) -> list[ PriceQuote ]:
    answer = get_json( SERPAPI_URL , { "engine": "google_flights" , "departure_id": origin , "arrival_id": destination ,
                                       "outbound_date": depart , "type": "2" , "currency": CURRENCY , "hl": "en" , "api_key": key } ,
                       cache=False )
    if _dict( answer ).get( "error" ) and not _dict( answer ).get( "best_flights" ):
        raise SourceError( "SerpApi: " + str( answer[ "error" ] )[ :200 ] )
    return parse_serpapi( answer , origin , destination , depart )


def flight_prices( origin: str , destination: str , depart: str , keys: dict[ str , str ] ) -> list[ PriceQuote ]:
    """Fares for a one-way flight, cheapest first. depart is YYYY-MM-DD, or
    YYYY-MM for Travelpayouts' whole-month view (SerpApi needs a day). Each
    keyed source is asked once; [] when none has a key."""
    origin , destination = origin.strip().upper() , destination.strip().upper()
    if not ( _IATA.match( origin ) and _IATA.match( destination ) and _DATE.match( depart ) ):
        return []
    found: list[ PriceQuote ] = []
    failure: SourceError | None = None
    asked = failed = 0
    if keys.get( "travelpayouts" ):
        asked += 1
        try:
            found += _travelpayouts( origin , destination , depart , keys[ "travelpayouts" ] )
        except SourceError as error:
            failure , failed = error , failed + 1
    if keys.get( "serpapi" ) and len( depart ) == 10:
        asked += 1
        try:
            found += _serpapi( origin , destination , depart , keys[ "serpapi" ] )
        except SourceError as error:
            failure , failed = error , failed + 1
    if failure is not None and failed == asked:
        raise failure
    return sorted( found , key=lambda quote: quote.amount )


# --- Parse.bot: Amtrak fares (unverified shapes) -----------------------------------------


def _first( item: dict , names: tuple[ str , ... ] ) -> Any:
    for name in names:
        if item.get( name ) not in ( None , "" ):
            return item[ name ]
    return None


def _find_rows( value: Any , depth: int = 0 ) -> list[ dict ]:
    """The list of trips somewhere in an answer of unknown shape: the first
    list of objects found, looking through wrapper objects."""
    if depth > 4:
        return []
    if isinstance( value , list ):
        rows = [ item for item in value if isinstance( item , dict ) ]
        if rows:
            return rows
        return []
    if isinstance( value , dict ):
        for name in ( "trains" , "trips" , "journeys" , "results" , "data" , "itineraries" , "fares" ):
            if name in value:
                rows = _find_rows( value[ name ] , depth + 1 )
                if rows:
                    return rows
        for inner in value.values():
            if isinstance( inner , ( dict , list ) ):
                rows = _find_rows( inner , depth + 1 )
                if rows:
                    return rows
    return []


def _fares_of( row: dict ) -> list[ tuple[ float , str , str ] ]:
    """( amount , fare class , currency ) pairs on one trip row."""
    out: list[ tuple[ float , str , str ] ] = []
    for name in ( "fares" , "fare_classes" , "accommodations" , "prices" , "options" ):
        for fare in row.get( name ) or []:
            if isinstance( fare , dict ):
                price = _first( fare , ( "price" , "amount" , "fare" , "total" , "lowest_price" ) )
                amount = _num( _dict( price ).get( "amount" ) if isinstance( price , dict ) else price )
                if amount is not None:
                    label = _first( fare , ( "name" , "class" , "fare_class" , "type" , "label" , "accommodation" ) )
                    currency = _first( fare , ( "currency" , "currency_code" ) ) or _first( _dict( price ) , ( "currency" , "currency_code" ) )
                    out.append( ( amount , str( label or "" ) , str( currency or "" ) ) )
    if out:
        return out
    price = _first( row , ( "price" , "lowest_fare" , "lowest_price" , "fare" , "min_price" , "total_price" , "amount" , "from_price" ) )
    amount = _num( _dict( price ).get( "amount" ) if isinstance( price , dict ) else price )
    if amount is None:
        return []
    currency = _first( row , ( "currency" , "currency_code" ) ) or ( _first( price , ( "currency" , "currency_code" ) ) if isinstance( price , dict ) else None )
    return [ ( amount , "" , str( currency or "" ) ) ]


def parse_parsebot( answer: Any , origin: str , destination: str , date: str ) -> list[ PriceQuote ]:
    out = []
    for row in _find_rows( answer ):
        number = _first( row , ( "train_number" , "trainNumber" , "number" , "train" ) )
        depart = _first( row , ( "departure_time" , "depart_time" , "departure" , "departs" , "depart" ) )
        route = _first( row , ( "route" , "route_name" , "service" , "train_name" , "name" ) )
        for amount , label , currency in _fares_of( row ):
            out.append( PriceQuote(
                amount=amount , currency=( currency or CURRENCY ).upper() , origin=origin , destination=destination ,
                depart=str( depart ) if isinstance( depart , str ) and depart else date , mode="rail" ,
                carrier=str( route or "Amtrak" ) , number=str( number or "" ) , fare_class=label ,
                found_at=datetime.now( timezone.utc ).isoformat( timespec="seconds" ) , source="parsebot" ,
            ) )
    return out


def amtrak_fares( origin_code: str , destination_code: str , date: str , keys: dict[ str , str ] ) -> list[ PriceQuote ]:
    """Amtrak fares between two station codes on date (YYYY-MM-DD), cheapest
    first, from Parse.bot's unofficial amtrak.com API. [] without its key."""
    key = keys.get( "parsebot" )
    origin , destination = origin_code.strip().upper() , destination_code.strip().upper()
    if not key or not ( _IATA.match( origin ) and _IATA.match( destination ) and len( date ) == 10 and _DATE.match( date ) ):
        return []
    answer = get_json( f"{PARSEBOT_BASE}/search_trains" , { "origin": origin , "destination": destination , "departure_date": date } ,
                       headers={ "X-API-Key": key } )
    return sorted( parse_parsebot( answer , origin , destination , date ) , key=lambda quote: quote.amount )
