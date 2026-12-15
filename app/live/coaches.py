"""Greyhound and FlixBus fares, from the search their shop runs on: every
departure of a day between two cities, its price and the seats left. No key.
It is not a documented service, so a changed answer reads as no fares.
"""
from __future__ import annotations

import concurrent.futures
import threading
import time
from dataclasses import dataclass
from typing import Any

from app.journey.geo import SourceError , get_json , parse_time

SEARCH_URL = "https://global.api.flixbus.com/search/service/v4/search"
CACHE_SECONDS = 15 * 60
CACHE_SIZE = 300
FALLBACK_CURRENCY = "EUR"   # for a country whose own the shop does not take

# The shop's answers are large, so only what is read from them is kept.
_cache: dict[ tuple , tuple[ float , list[ "CoachFare" ] ] ] = {}
_asking: dict[ tuple , threading.Lock ] = {}   # so a day wanted twice at once is asked for once
_lock = threading.Lock()
pool = concurrent.futures.ThreadPoolExecutor( max_workers=4 , thread_name_prefix="coach-fares" )


@dataclass( frozen=True )
class CoachFare:
    depart: str            # ISO 8601 with offset
    arrive: str
    amount: float          # one adult, booking fee included
    currency: str
    seats: int | None      # left on sale; None when not said
    on_sale: bool


def parse( answer: Any , currency: str ) -> list[ CoachFare ]:
    """The departures in an answer, by leaving time. Anything not shaped as
    expected is left out."""
    out = []
    for trip in ( answer.get( "trips" ) if isinstance( answer , dict ) else None ) or []:
        results = trip.get( "results" ) if isinstance( trip , dict ) else None
        for item in results.values() if isinstance( results , dict ) else []:
            try:
                price = item[ "price" ]
                amount = float( price.get( "total_with_platform_fee" ) or price[ "total" ] )
                depart , arrive = str( item[ "departure" ][ "date" ] ) , str( item[ "arrival" ][ "date" ] )
                if parse_time( depart ).tzinfo is None or parse_time( arrive ).tzinfo is None:
                    continue
                seats = ( item.get( "available" ) or {} ).get( "seats" )
                out.append( CoachFare( depart=depart , arrive=arrive , amount=round( amount , 2 ) , currency=currency ,
                                       seats=seats if isinstance( seats , int ) else None , on_sale=item.get( "status" ) == "available" and amount > 0 ) )
            except ( AttributeError , KeyError , TypeError , ValueError ):
                continue
    return sorted( out , key=lambda fare: ( parse_time( fare.depart ) , parse_time( fare.arrive ) , fare.amount ) )


def search( from_id: str , to_id: str , day: str , currency: str ) -> list[ CoachFare ]:
    """Every departure between two of the shop's cities on a day (YYYY-MM-DD,
    where it leaves) and just after its midnight. Raises SourceError."""
    marker = ( from_id , to_id , day , currency )
    with _lock:
        asking = _asking.setdefault( marker , threading.Lock() )
    with asking:
        with _lock:
            hit = _cache.get( marker )
        if hit and time.time() - hit[ 0 ] < CACHE_SECONDS:
            return hit[ 1 ]
        try:
            found = _search( *marker )
        except SourceError as error:
            if "currency" not in str( error ).lower() or currency == FALLBACK_CURRENCY:
                raise
            found = _search( from_id , to_id , day , FALLBACK_CURRENCY )
        with _lock:
            _cache.pop( marker , None )
            _cache[ marker ] = ( time.time() , found )
            while len( _cache ) > CACHE_SIZE:
                oldest = next( iter( _cache ) )
                _cache.pop( oldest )
                _asking.pop( oldest , None )
        return found


def _search( from_id: str , to_id: str , day: str , currency: str ) -> list[ CoachFare ]:
    year , month , date = day.split( "-" )
    return parse( get_json( SEARCH_URL , {
        "from_city_id": from_id , "to_city_id": to_id , "departure_date": f"{date}.{month}.{year}" , "products": '{"adult":1}' ,
        "currency": currency , "locale": "en_US" , "search_by": "cities" , "include_after_midnight_rides": "1" } , timeout=10.0 , cache=False ) , currency )
