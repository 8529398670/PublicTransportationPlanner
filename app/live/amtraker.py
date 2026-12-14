"""Amtraker (https://amtraker.com, free, no key): live Amtrak train positions and
times. https://api.amtraker.com/v3 -- /trains, /trains/{number}, /stations.

Train data from Amtraker (amtraker.com), itself built on Amtrak's public feeds.
"""
from __future__ import annotations

from datetime import datetime

from app.journey.geo import SourceError , get_json , haversine_m
from app.live.types import StationTime , TrainRun

BASE = "https://api.amtraker.com/v3"
ATTRIBUTION = "Train data from Amtraker (amtraker.com)"


def _text( value: object ) -> str:
    return value if isinstance( value , str ) else ""


def _when( value: str ) -> datetime | None:
    try:
        return datetime.fromisoformat( value ) if value else None
    except ValueError:
        return None


def _minutes( actual: str , scheduled: str ) -> float | None:
    a , s = _when( actual ) , _when( scheduled )
    if a is None or s is None or ( a.tzinfo is None ) != ( s.tzinfo is None ):
        return None
    return round( ( a - s ).total_seconds() / 60 , 1 )


def _stations( timeout: float = 20.0 ) -> dict[ str , dict ]:
    answer = get_json( f"{BASE}/stations" , timeout=timeout )
    if not isinstance( answer , dict ):
        raise SourceError( "Amtraker: unexpected stations answer" )
    return { code: item for code , item in answer.items() if isinstance( item , dict ) }


def _delay( stops: list[ dict ] ) -> float | None:
    """Minutes late (+) or early (-) at the latest stop the train has passed or
    reached, else at the next one."""
    passed = [ stop for stop in stops if stop.get( "status" ) in ( "Departed" , "Station" ) ]
    for stop in reversed( passed ):
        found = _minutes( _text( stop.get( "dep" ) ) , _text( stop.get( "schDep" ) ) )
        if found is None:
            found = _minutes( _text( stop.get( "arr" ) ) , _text( stop.get( "schArr" ) ) )
        if found is not None:
            return found
    for stop in stops:
        if stop.get( "status" ) in ( "Departed" , "Station" ):
            continue
        found = _minutes( _text( stop.get( "arr" ) ) , _text( stop.get( "schArr" ) ) )
        if found is None:
            found = _minutes( _text( stop.get( "dep" ) ) , _text( stop.get( "schDep" ) ) )
        if found is not None:
            return found
    return None


def parse_run( run: dict , stations: dict[ str , dict ] ) -> TrainRun:
    stops = [ stop for stop in run.get( "stations" ) or [] if isinstance( stop , dict ) ]
    out = []
    for stop in stops:
        code = _text( stop.get( "code" ) )
        known = stations.get( code , {} )
        out.append( StationTime(
            code=code , name=_text( stop.get( "name" ) ) or _text( known.get( "name" ) ) ,
            lat=float( known.get( "lat" ) or 0.0 ) , lon=float( known.get( "lon" ) or 0.0 ) ,
            scheduled_arrival=_text( stop.get( "schArr" ) ) , scheduled_departure=_text( stop.get( "schDep" ) ) ,
            arrival=_text( stop.get( "arr" ) ) , departure=_text( stop.get( "dep" ) ) , status=_text( stop.get( "status" ) ) ,
        ) )
    first = out[ 0 ] if out else None
    left = ( first.scheduled_departure or first.scheduled_arrival ) if first else ""
    return TrainRun(
        number=_text( run.get( "trainNum" ) ) , route=_text( run.get( "routeName" ) ) ,
        origin_code=_text( run.get( "origCode" ) ) , destination_code=_text( run.get( "destCode" ) ) ,
        service_date=left[ :10 ] , state=_text( run.get( "trainState" ) ) , delay_minutes=_delay( stops ) ,
        stations=out , updated_at=_text( run.get( "updatedAt" ) ) , source="amtraker" ,
    )


def trains( number: str ) -> list[ TrainRun ]:
    """The current runs of one train number (usually one; two when a train
    from yesterday has not finished)."""
    number = str( number ).strip().upper().replace( " " , "" )
    if not number.isalnum():
        return []
    answer = get_json( f"{BASE}/trains/{number}" )
    if answer == []:
        return []   # Amtraker's answer when that train is not running now
    if not isinstance( answer , dict ):
        raise SourceError( "Amtraker: unexpected train answer" )
    runs = [ run for value in answer.values() if isinstance( value , list ) for run in value if isinstance( run , dict ) ]
    if not runs:
        return []
    stations = _stations()
    return [ parse_run( run , stations ) for run in runs ]


def station_near( lat: float , lon: float , within_m: float = 1500 ) -> StationTime | None:
    """The Amtrak station nearest a point, if one is within within_m."""
    best: tuple[ float , str , dict ] | None = None
    for code , item in _stations().items():
        try:
            distance = haversine_m( ( lat , lon ) , ( float( item[ "lat" ] ) , float( item[ "lon" ] ) ) )
        except ( KeyError , TypeError , ValueError ):
            continue
        if distance <= within_m and ( best is None or distance < best[ 0 ] ):
            best = ( distance , code , item )
    if best is None:
        return None
    _ , code , item = best
    return StationTime( code=code , name=_text( item.get( "name" ) ) , lat=float( item[ "lat" ] ) , lon=float( item[ "lon" ] ) )
