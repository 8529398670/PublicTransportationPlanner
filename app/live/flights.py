"""Flight schedules and status: AeroDataBox (via RapidAPI) when its key is set,
otherwise Aviationstack.

AeroDataBox: https://aerodatabox.p.rapidapi.com, headers X-RapidAPI-Key and
X-RapidAPI-Host. Schedules come from the airport departures board
(/flights/airports/iata/{origin}/{from}/{to}, at most 12 hours a call, so two
calls a day) kept to the destination; status from /flights/number/{number}/{date}.
Aviationstack: https://api.aviationstack.com/v1/flights, access_key parameter.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.journey.geo import SourceError , get_json
from app.live.types import FlightSchedule

ADB_HOST = "aerodatabox.p.rapidapi.com"
ADB_BASE = f"https://{ADB_HOST}"
AVIATIONSTACK_URL = "https://api.aviationstack.com/v1/flights"

_IATA = re.compile( r"^[A-Za-z0-9]{3}$" )
_NUMBER = re.compile( r"^[A-Za-z0-9]{2,3}\s?\d{1,4}[A-Za-z]?$" )
_DATE = re.compile( r"^\d{4}-\d\d-\d\d$" )


def _dict( value: Any ) -> dict:
    return value if isinstance( value , dict ) else {}


def _iso( value: Any ) -> str:
    """AeroDataBox writes "2026-12-14 08:30-05:00"; make it ISO 8601."""
    text = value if isinstance( value , str ) else ""
    return re.sub( r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d)" , r"\1T\2" , text )


def _minutes( estimate: str , scheduled: str ) -> float | None:
    try:
        return round( ( datetime.fromisoformat( estimate ) - datetime.fromisoformat( scheduled ) ).total_seconds() / 60 , 1 )
    except ValueError:
        return None


# --- AeroDataBox --------------------------------------------------------------------


def _adb_headers( key: str ) -> dict[ str , str ]:
    return { "X-RapidAPI-Key": key , "X-RapidAPI-Host": ADB_HOST }


def _adb_time( movement: dict , name: str ) -> str:
    return _iso( _dict( movement.get( name ) ).get( "local" ) )


def parse_adb( item: dict , origin: str = "" , destination: str = "" ) -> FlightSchedule:
    """One AeroDataBox flight. On an airport board the item has the board's
    own movement as "departure" (or "movement") and the other end as "arrival"."""
    dep = _dict( item.get( "departure" ) ) or _dict( item.get( "movement" ) )
    arr = _dict( item.get( "arrival" ) )
    scheduled_dep = _adb_time( dep , "scheduledTime" )
    revised_dep = _adb_time( dep , "revisedTime" ) or _adb_time( dep , "predictedTime" )
    scheduled_arr = _adb_time( arr , "scheduledTime" )
    revised_arr = _adb_time( arr , "revisedTime" ) or _adb_time( arr , "predictedTime" )
    number = re.sub( r"\s+" , "" , str( item.get( "number" ) or "" ) )
    delay = _minutes( revised_dep , scheduled_dep ) if revised_dep and scheduled_dep else None
    if delay is None and revised_arr and scheduled_arr:
        delay = _minutes( revised_arr , scheduled_arr )
    return FlightSchedule(
        number=number , airline=str( _dict( item.get( "airline" ) ).get( "name" ) or "" ) ,
        origin=str( _dict( dep.get( "airport" ) ).get( "iata" ) or origin ) ,
        destination=str( _dict( arr.get( "airport" ) ).get( "iata" ) or _dict( _dict( item.get( "movement" ) ).get( "airport" ) ).get( "iata" ) or destination ) ,
        departure=scheduled_dep , arrival=scheduled_arr , departure_estimate=revised_dep , arrival_estimate=revised_arr ,
        delay_minutes=delay , state=str( item.get( "status" ) or "" ) , source="aerodatabox" ,
    )


def _adb_schedule( origin: str , destination: str , date: str , key: str ) -> list[ FlightSchedule ]:
    out: list[ FlightSchedule ] = []
    for start , end in ( ( "00:00" , "11:59" ) , ( "12:00" , "23:59" ) ):
        answer = get_json( f"{ADB_BASE}/flights/airports/iata/{origin}/{date}T{start}/{date}T{end}" , {
            "direction": "Departure" , "withCancelled": "false" , "withCodeshared": "false" , "withCargo": "false" ,
            "withPrivate": "false" , "withLocation": "false" } , headers=_adb_headers( key ) )
        for item in _dict( answer ).get( "departures" ) or []:
            if not isinstance( item , dict ):
                continue
            flight = parse_adb( item , origin , destination )
            if flight.destination.upper() == destination:
                out.append( flight )
    return sorted( out , key=lambda flight: flight.departure )


def _adb_status( number: str , date: str , key: str ) -> FlightSchedule | None:
    answer = get_json( f"{ADB_BASE}/flights/number/{number}/{date}" , headers=_adb_headers( key ) )
    items = answer if isinstance( answer , list ) else _dict( answer ).get( "flights" ) or []
    found = [ parse_adb( item ) for item in items if isinstance( item , dict ) ]
    return found[ 0 ] if found else None


# --- Aviationstack ---------------------------------------------------------------------


def parse_aviationstack( item: dict ) -> FlightSchedule:
    dep , arr = _dict( item.get( "departure" ) ) , _dict( item.get( "arrival" ) )
    flight = _dict( item.get( "flight" ) )
    delay = dep.get( "delay" )
    scheduled_dep , estimated_dep = str( dep.get( "scheduled" ) or "" ) , str( dep.get( "actual" ) or dep.get( "estimated" ) or "" )
    return FlightSchedule(
        number=str( flight.get( "iata" ) or flight.get( "number" ) or "" ) , airline=str( _dict( item.get( "airline" ) ).get( "name" ) or "" ) ,
        origin=str( dep.get( "iata" ) or "" ) , destination=str( arr.get( "iata" ) or "" ) ,
        departure=scheduled_dep , arrival=str( arr.get( "scheduled" ) or "" ) ,
        departure_estimate=estimated_dep , arrival_estimate=str( arr.get( "actual" ) or arr.get( "estimated" ) or "" ) ,
        delay_minutes=float( delay ) if isinstance( delay , ( int , float ) ) else None ,
        state=str( item.get( "flight_status" ) or "" ) , source="aviationstack" ,
    )


def _aviationstack( params: dict[ str , str ] , key: str ) -> list[ dict ]:
    answer = _dict( get_json( AVIATIONSTACK_URL , { "access_key": key , "limit": "100" , **params } ) )
    if answer.get( "error" ):
        raise SourceError( "Aviationstack: " + str( _dict( answer[ "error" ] ).get( "message" ) or "refused" )[ :200 ] )
    return [ item for item in answer.get( "data" ) or [] if isinstance( item , dict ) ]


def _aviationstack_schedule( origin: str , destination: str , date: str , key: str ) -> list[ FlightSchedule ]:
    base = { "dep_iata": origin , "arr_iata": destination }
    try:
        rows = _aviationstack( { **base , "flight_date": date } , key )
    except SourceError:
        rows = _aviationstack( base , key )   # the free plan has no date filter: today's flights
    flights = [ parse_aviationstack( item ) for item in rows ]
    return sorted( ( flight for flight in flights if flight.departure.startswith( date ) ) , key=lambda flight: flight.departure )


def _aviationstack_status( number: str , date: str , key: str ) -> FlightSchedule | None:
    try:
        rows = _aviationstack( { "flight_iata": number , "flight_date": date } , key )
    except SourceError:
        rows = _aviationstack( { "flight_iata": number } , key )
    flights = [ parse_aviationstack( item ) for item in rows ]
    on_day = [ flight for flight in flights if flight.departure.startswith( date ) ]
    return on_day[ 0 ] if on_day else None


# --- the two the app asks ------------------------------------------------------------------


def schedule( origin: str , destination: str , date: str , keys: dict[ str , str ] ) -> list[ FlightSchedule ]:
    """The flights scheduled from origin to destination (IATA codes) on date
    (YYYY-MM-DD, local), earliest first. [] when no flight key is set."""
    origin , destination = origin.strip().upper() , destination.strip().upper()
    if not ( _IATA.match( origin ) and _IATA.match( destination ) and _DATE.match( date ) ):
        return []
    failure: SourceError | None = None
    if keys.get( "aerodatabox" ):
        try:
            return _adb_schedule( origin , destination , date , keys[ "aerodatabox" ] )
        except SourceError as error:
            failure = error
    if keys.get( "aviationstack" ):
        return _aviationstack_schedule( origin , destination , date , keys[ "aviationstack" ] )
    if failure is not None:
        raise failure
    return []


def status( number: str , date: str , keys: dict[ str , str ] ) -> FlightSchedule | None:
    """One flight's schedule and live status on date, or None."""
    number = re.sub( r"\s+" , "" , number ).upper()
    if not ( _NUMBER.match( number ) and _DATE.match( date ) ):
        return None
    failure: SourceError | None = None
    if keys.get( "aerodatabox" ):
        try:
            return _adb_status( number , date , keys[ "aerodatabox" ] )
        except SourceError as error:
            failure = error
    if keys.get( "aviationstack" ):
        return _aviationstack_status( number , date , keys[ "aviationstack" ] )
    if failure is not None:
        raise failure
    return None
