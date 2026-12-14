"""Small shared helpers: distances, times, polylines, and a cached JSON GET."""
from __future__ import annotations

import json
import math
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from datetime import datetime , timedelta , timezone
from typing import Any

USER_AGENT = "PublicTransportationPlanner/1.0 (self-hosted trip planner)"
CACHE_SECONDS = 15 * 60
CACHE_SIZE = 400


class SourceError( Exception ):
    """A journey source could not answer: no data there, a refused key, no reply."""


def haversine_m( a: tuple[ float , float ] , b: tuple[ float , float ] ) -> float:
    lat1 , lon1 = map( math.radians , a )
    lat2 , lon2 = map( math.radians , b )
    h = math.sin( ( lat2 - lat1 ) / 2 ) ** 2 + math.cos( lat1 ) * math.cos( lat2 ) * math.sin( ( lon2 - lon1 ) / 2 ) ** 2
    return 2 * 6371000.0 * math.asin( min( 1.0 , math.sqrt( h ) ) )


def parse_time( value: str ) -> datetime:
    return datetime.fromisoformat( value.replace( "Z" , "+00:00" ) )


def iso( moment: datetime ) -> str:
    return moment.astimezone( timezone.utc ).strftime( "%Y-%m-%dT%H:%M:%SZ" )


def shift( value: str , seconds: float ) -> str:
    return iso( parse_time( value ) + timedelta( seconds=seconds ) )


def now_iso() -> str:
    return iso( datetime.now( timezone.utc ) )


def decode_polyline( text: str , precision: int = 5 ) -> list[ list[ float ] ]:
    """Google's encoded polyline, at any precision (Transitous uses 7)."""
    coords: list[ list[ float ] ] = []
    index = lat = lon = 0
    factor = 10 ** precision
    while index < len( text ):
        for which in ( 0 , 1 ):
            shift_bits = result = 0
            while True:
                byte = ord( text[ index ] ) - 63
                index += 1
                result |= ( byte & 0x1F ) << shift_bits
                shift_bits += 5
                if byte < 0x20:
                    break
            delta = ~( result >> 1 ) if result & 1 else result >> 1
            if which == 0:
                lat += delta
            else:
                lon += delta
        coords.append( [ round( lat / factor , 6 ) , round( lon / factor , 6 ) ] )
    return coords


def thin( coords: list[ list[ float ] ] , most: int = 400 ) -> list[ list[ float ] ]:
    """Keep a line light enough to send to the page."""
    if len( coords ) <= most:
        return coords
    step = len( coords ) / most
    out = [ coords[ int( i * step ) ] for i in range( most ) ]
    out.append( coords[ -1 ] )
    return out


_lock = threading.Lock()
_cache: OrderedDict[ str , tuple[ float , Any ] ] = OrderedDict()


# How often a 429 (too many requests) is waited out before giving up.
RETRIES_429 = 2


def get_json( url: str , params: dict[ str , Any ] | list[ tuple[ str , Any ] ] | None = None , * ,
              headers: dict[ str , str ] | None = None , body: Any = None , timeout: float = 20.0 ,
              cache: bool = True ) -> Any:
    """GET (POST with body) and decode JSON, cached for CACHE_SECONDS. Errors
    become SourceError with no query string in the text (it may hold a key)."""
    full = url + ( "?" + urllib.parse.urlencode( params , safe=",:;" ) if params else "" )
    marker = full + ( json.dumps( body , sort_keys=True ) if body is not None else "" ) + json.dumps( headers or {} , sort_keys=True )
    if cache:
        with _lock:
            hit = _cache.get( marker )
            if hit and time.time() - hit[ 0 ] < CACHE_SECONDS:
                _cache.move_to_end( marker )
                return hit[ 1 ]
    sent = { "User-Agent": USER_AGENT , "Accept": "application/json" }
    data = None
    if body is not None:
        data = json.dumps( body ).encode( "utf-8" )
        sent[ "Content-Type" ] = "application/json"
    sent.update( headers or {} )
    request = urllib.request.Request( full , data=data , headers=sent , method="POST" if data is not None else "GET" )
    host = urllib.parse.urlsplit( url ).netloc
    for attempt in range( RETRIES_429 + 1 ):
        try:
            with urllib.request.urlopen( request , timeout=timeout ) as response:  # noqa: S310 -- configured https addresses
                answer = json.loads( response.read() )
            break
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt < RETRIES_429:
                # A shared free service asking us to slow down: wait as told (briefly) and try once more.
                wait = error.headers.get( "Retry-After" , "" ) if error.headers else ""
                time.sleep( min( float( wait ) if wait.replace( "." , "" , 1 ).isdigit() else 1.5 * ( attempt + 1 ) , 6.0 ) )
                continue
            detail = ""
            try:
                detail = error.read()[ :300 ].decode( "utf-8" , "replace" )
            except OSError:
                pass
            if "<html" in detail.lower():
                detail = ""   # an error page, not a message
            if error.code == 429:
                detail = "too many requests just now; try again in a minute"
            raise SourceError( f"HTTP {error.code} from {host}: {detail}".strip().rstrip( ":" ) ) from None
        except ( OSError , ValueError ) as error:
            raise SourceError( f"no answer from {host}: {error}" ) from None
    if cache:
        with _lock:
            _cache[ marker ] = ( time.time() , answer )
            while len( _cache ) > CACHE_SIZE:
                _cache.popitem( last=False )
    return answer
