"""Every way to ride one leg: all the departures of every operator over the
next hours (not just the one the planner picked), the ride by road, and
flights when it is far enough, each with where to book it.

Each kind of ride is asked for on its own. Asked together, the planner only
answers with the rides nothing else beats, so a fast train would hide every
bus. Only free sources are asked: this runs for each leg of a trip, which
would use up the keyed sources' quotas.
"""
from __future__ import annotations

import concurrent.futures
import copy
from dataclasses import dataclass , field , replace
from datetime import timedelta

from app.journey import coaches , transitous
from app.journey.booking import Booker , is_flix
from app.journey.compose import Ask , Problem , Sources , _direct_road , _flights , _wrap_transit , retime
from app.journey.geo import SourceError , haversine_m , now_iso , parse_time , thin
from app.journey.model import FLIGHT , HAIL , SELF , TRANSIT , WATER , Itinerary , Leg , Link , Place

LOCAL_M = 60000          # under this, city transit can do it and buses run all day
LOCAL_HOURS = 4          # so a shorter look ahead is enough
ROAD_MAX_M = 500000      # no taxi offered for further than this
MOST_PER_KIND = 60
BEYOND = 3               # when nothing runs in the window, the next few after it
LINE_POINTS = 120        # map points kept per leg: there are many rides

KINDS: dict[ str , list[ str ] ] = {
    "bus": [ "coach" , "bus" ] ,
    "train": [ "rail" , "high_speed_rail" , "long_distance_rail" , "night_rail" ] ,
    "metro": [ "subway" , "tram" , "cable" ] ,
    "ferry": [ "ferry" ] ,
}
WALK_REACH_DEG = 0.03    # about half an hour's walk
_pool = concurrent.futures.ThreadPoolExecutor( max_workers=4 , thread_name_prefix="ride-options" )


@dataclass
class Ride:
    kind: str                 # bus, train, metro, ferry, flight, road
    operator: str
    line: str
    itinerary: Itinerary
    book: list[ Link ] = field( default_factory=list )


@dataclass
class Options:
    rides: list[ Ride ]
    book: list[ Link ]        # where the leg as planned is booked
    compare: list[ Link ]     # sites that search every operator
    problems: list[ Problem ]


def main_leg( itinerary: Itinerary ) -> Leg | None:
    """The ride an itinerary is about: its longest timetabled leg."""
    timed = [ leg for leg in itinerary.legs if leg.family in ( TRANSIT , WATER , FLIGHT ) ]
    return max( timed , key=lambda leg: leg.seconds , default=None )


def _kinds_near( sources: Sources , place: Place ) -> set[ str ]:
    """The kinds with a stop in walking reach; all of them when that cannot
    be told."""
    try:
        stops = transitous.stops_near( sources.transitous_url , place.lat , place.lon , WALK_REACH_DEG )
    except SourceError:
        return set( KINDS )
    served = { mode for stop in stops for mode in stop.get( "modes" , [] ) }
    return { kind for kind , modes in KINDS.items() if served & { name for mode in modes for name in transitous.TO_MOTIS[ mode ] } }


def _asks( sources: Sources , origin: Place , destination: Place , local: bool , mode: str ) -> dict[ str , tuple[ bool , ... ] ]:
    """Which kinds to ask for, and for each whether from stops on foot
    (False), from stations a ride away (True), or the one then the other. The
    timetable source paces its callers, so nothing hopeless is asked."""
    walkable = _kinds_near( sources , origin ) & _kinds_near( sources , destination )
    asks: dict[ str , tuple[ bool , ... ] ] = {}
    for kind , modes in KINDS.items():
        if local:
            if kind in walkable:
                asks[ kind ] = ( False , )
        elif kind in ( "bus" , "train" ) or kind == "ferry" and ( kind in walkable or mode in modes ):
            asks[ kind ] = ( False , True ) if kind in walkable else ( True , )
    return asks


def _timetabled( sources: Sources , ask: Ask , kind: str , ways: tuple[ bool , ... ] , hours: int ) -> list[ Itinerary ]:
    """One kind's departures, from the first of ways (see _asks) that has any."""
    origin , destination = ask.points
    until = parse_time( ask.when ) + timedelta( hours=hours )
    for by_car in ways:
        found = transitous.plan(
            sources.transitous_url , origin , destination , when=ask.when , transit_modes=KINDS[ kind ] , car_access=by_car ,
            max_access_seconds=1800 , max_walk_seconds=1800 , count=5 , window_seconds=hours * 3600 , timeout=sources.timeout )
        found = _distinct( [ it for it in found if _about( it , kind ) ] )
        if by_car:
            found = _wrap_transit( ask , sources , found , origin , destination )
            for itinerary in found:
                retime( itinerary , ask.when , False )
        if found:
            inside = [ it for it in found if parse_time( it.legs[ 0 ].start ) <= until ]
            return inside[ :MOST_PER_KIND ] or found[ :BEYOND ]
    return []


def _about( itinerary: Itinerary , kind: str ) -> bool:
    ride = main_leg( itinerary )
    if ride is None or ride.mode not in KINDS[ kind ]:
        return False
    return sum( leg.seconds for leg in itinerary.legs if leg.family in ( HAIL , SELF ) ) <= ride.seconds


def _distinct( found: list[ Itinerary ] ) -> list[ Itinerary ]:
    """One itinerary per departure, by leaving time. The planner also answers
    with the same bus caught one stop on by way of a city bus: the one with
    the fewest changes is kept."""
    best: dict[ tuple , Itinerary ] = {}
    for itinerary in found:
        ride = main_leg( itinerary )
        key = ( ride.mode , ride.operator , ride.line , ride.number , ride.end )
        if key not in best or ( itinerary.transfers , itinerary.seconds ) < ( best[ key ].transfers , best[ key ].seconds ):
            best[ key ] = itinerary
    return sorted( best.values() , key=lambda it: parse_time( it.legs[ 0 ].start ) )


def _road( sources: Sources , ask: Ask ) -> list[ Itinerary ]:
    """Each ride by road as an itinerary of its own."""
    origin , destination = ask.points
    if haversine_m( origin.point() , destination.point() ) > ROAD_MAX_M:
        return []
    out = []
    for itinerary in _direct_road( ask , sources , origin , destination ):
        leg = itinerary.legs[ 0 ]
        out.append( itinerary )
        for option in leg.options:
            other = copy.copy( leg )
            other.mode , other.seconds , other.cost = option.mode , option.seconds , option.cost
            other.links , other.options , other.notes = list( option.links ) , [] , ""
            out.append( Itinerary( legs=[ other ] , sources=[ "road" ] ) )
        leg.options = []
    for itinerary in out:
        retime( itinerary , ask.when , False )
    return out


def ride_options( sources: Sources , origin: Place , destination: Place , when: str = "" , hours: int = 24 ,
                  operator: str = "" , planned_start: str = "" , mode: str = "" ) -> Options:
    """Every ride found from origin to destination leaving within hours of
    when. operator and planned_start are the leg as planned, to say where that
    one is booked."""
    when = when or now_iso()
    sources = replace( sources , data_keys={} , others={} )
    ask = Ask( points=[ origin , destination ] , when=when )
    straight = haversine_m( origin.point() , destination.point() )
    local = straight < LOCAL_M
    problems: list[ Problem ] = []
    jobs: dict[ str , concurrent.futures.Future ] = {}
    if sources.transitous_url:
        for kind , ways in _asks( sources , origin , destination , local , mode ).items():
            jobs[ kind ] = _pool.submit( _timetabled , sources , ask , kind , ways , min( hours , LOCAL_HOURS ) if local else hours )
    jobs[ "flight" ] = _pool.submit( _flights , ask , sources , origin , destination , when , problems )
    jobs[ "road" ] = _pool.submit( _road , sources , ask )
    booker = Booker( sources.transitous_url , origin , destination , priced=sources.coach_fares )
    ways: list[ tuple[ str , Itinerary ] ] = []
    for kind , job in jobs.items():
        try:
            found = job.result( timeout=sources.timeout * 3 )
        except SourceError as error:
            problems.append( Problem( kind , str( error ) ) )
            continue
        except concurrent.futures.TimeoutError:
            problems.append( Problem( kind , "took too long" ) )
            continue
        except Exception as error:  # noqa: BLE001 -- one kind failing never hides the rest
            problems.append( Problem( kind , f"failed: {error}" ) )
            continue
        for itinerary in found:
            if kind == "flight":
                retime( itinerary , when , False )
            ways.append( ( kind , itinerary ) )
    if sources.coach_fares:
        problems.extend( Problem( "coach fares" , text ) for text in coaches.price( sources.transitous_url , [ itinerary for _kind , itinerary in ways ] ) )
    rides = [ _ride( booker , kind , itinerary , sources.transitous_url ) for kind , itinerary in ways ]
    published = next( ( leg.links for ride in rides for leg in ride.itinerary.legs if operator and leg.operator == operator ) , [] )
    book = booker.operator( operator , planned_start or when , published ) if operator else []
    ferry = mode == "ferry" or any( ride.kind == "ferry" for ride in rides )
    return Options( rides=rides , book=book , problems=problems , compare=booker.compare( planned_start or when , ferry , book ) )


def _ride( booker: Booker , kind: str , itinerary: Itinerary , url: str ) -> Ride:
    ride = main_leg( itinerary ) or itinerary.legs[ 0 ]
    for leg in itinerary.legs:
        leg.coords = thin( leg.coords , LINE_POINTS )
        if leg.family == TRANSIT and leg.operator and not ( leg.cost and is_flix( leg.operator ) ):   # priced ones have their ticket's link
            # A connecting ride is sold from its own first stop to its own last.
            sold = booker if leg is ride and itinerary.transfers == 0 else Booker( url , leg.origin , leg.destination )
            leg.links = sold.operator( leg.operator , leg.start , leg.links )
    book: dict[ str , tuple[ Link , Leg ] ] = {}
    for leg in itinerary.legs:
        if leg is ride or leg.family in ( TRANSIT , WATER , FLIGHT ):
            for link in leg.links:
                book.setdefault( link.url , ( link , leg ) )
    # Two tickets from one seller say which is which.
    labels = [ link.label for link , _leg in book.values() ]
    tickets = [ Link( f"{link.label} to {leg.destination.name}" , link.url ) if labels.count( link.label ) > 1 else link for link , leg in book.values() ]
    return Ride( kind=kind , operator=ride.operator , line=ride.line , itinerary=itinerary , book=tickets )
