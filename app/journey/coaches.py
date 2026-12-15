"""Real Greyhound and FlixBus fares on the legs of a trip.

Rides that follow each other on the two (they are one company) are priced as
one ticket, its fare on the first of them, and where the shop sells no such
ticket, each as its own. A departure is the shop's when it leaves and arrives when the timetable says, give or take a
few minutes; one the shop does not list keeps no fare.
"""
from __future__ import annotations

import concurrent.futures
import time

from app.journey.booking import Booker , is_flix
from app.journey.geo import SourceError , parse_time
from app.journey.model import WALK , Cost , Itinerary , Leg
from app.live import coaches
from app.live.coaches import CoachFare

SLACK_SECONDS = 10 * 60    # timetable and shop can differ by this much
MOST_TICKETS = 8           # pairs of places looked up at once, see price()
WAIT_SECONDS = 15.0        # for all of those together
FEW_SEATS = 10


def runs( itinerary: Itinerary ) -> list[ list[ Leg ] ]:
    """The Greyhound and FlixBus legs, grouped into tickets."""
    out: list[ list[ Leg ] ] = []
    joined = False
    for leg in itinerary.legs:
        if is_flix( leg.operator ) and leg.start and leg.end and not leg.locked:
            if joined:
                out[ -1 ].append( leg )
            else:
                out.append( [ leg ] )
            joined = True
        elif leg.family != WALK:
            joined = False
    return out


def match( fares: list[ CoachFare ] , start: str , end: str ) -> CoachFare | None:
    """The fare of the departure with these times."""
    def off( a: str , b: str ) -> float:
        return abs( ( parse_time( a ) - parse_time( b ) ).total_seconds() )

    near = [ ( off( fare.depart , start ) + off( fare.arrive , end ) , not fare.on_sale , fare.amount , n ) for n , fare in enumerate( fares )
             if off( fare.depart , start ) <= SLACK_SECONDS and off( fare.arrive , end ) <= SLACK_SECONDS ]
    return fares[ min( near )[ 3 ] ] if near else None


def price( url: str , itineraries: list[ Itinerary ] ) -> list[ str ]:
    """Puts the fares on the itineraries' legs; what went wrong, if anything.
    url is Transitous', whose geocoder names the cities."""
    whole = [ run for itinerary in itineraries for run in runs( itinerary ) ]
    problems = _price( url , whole )
    if not problems:
        problems = _price( url , [ [ leg ] for run in whole if len( run ) > 1 and not any( leg.cost or leg.notes for leg in run ) for leg in run ] )
    return problems


def _price( url: str , wanted: list[ list[ Leg ] ] ) -> list[ str ]:
    tickets: dict[ tuple , tuple[ Booker , list[ list[ Leg ] ] ] ] = {}
    for run in wanted:
        origin , destination = run[ 0 ].origin , run[ -1 ].destination
        # Stops this close together are in the same city.
        key = ( round( origin.lat , 2 ) , round( origin.lon , 2 ) , round( destination.lat , 2 ) , round( destination.lon , 2 ) )
        if key not in tickets and len( tickets ) < MOST_TICKETS:
            tickets[ key ] = ( Booker( url , origin , destination ) , [] )
        if key in tickets:
            tickets[ key ][ 1 ].append( run )
    until = time.monotonic() + WAIT_SECONDS
    jobs = [ ( booker , found , coaches.pool.submit( _matched , booker , found ) ) for booker , found in tickets.values() ]
    problems: list[ str ] = []
    for booker , found , job in jobs:
        try:
            fares = job.result( timeout=max( 0.1 , until - time.monotonic() ) )
        except concurrent.futures.TimeoutError:
            problems.append( "took too long" )
            continue
        except SourceError as error:
            problems.append( str( error ) )
            continue
        for run , fare in zip( found , fares ):
            if fare is not None:
                _put( booker , run , fare )
    return sorted( set( problems ) )


def _matched( booker: Booker , found: list[ list[ Leg ] ] ) -> list[ CoachFare | None ]:
    """Each ticket's fare; a day is only asked for once (see coaches.search)."""
    return [ match( booker.fares( run[ 0 ].start ) , run[ 0 ].start , run[ -1 ].end ) for run in found ]


def _note( leg: Leg , text: str ) -> None:
    leg.notes = f"{leg.notes} {text}".strip()


def _put( booker: Booker , run: list[ Leg ] , fare: CoachFare ) -> None:
    first , seller = run[ 0 ] , booker.flix_name
    if not fare.on_sale:
        _note( first , f"{seller} is not selling this departure now: sold out or closed." )
        return
    links = booker.operator( first.operator , first.start , [] )
    first.cost = Cost( amount=fare.amount , currency=fare.currency , estimate=False )
    through = f" to {run[ -1 ].destination.name}" if len( run ) > 1 else ""
    seats = f" {fare.seats} seat{'' if fare.seats == 1 else 's'} left." if fare.seats is not None and fare.seats <= FEW_SEATS else ""
    _note( first , f"{seller} fare{through}: {fare.amount:.2f} {fare.currency} for one adult, booking fee included.{seats}" )
    for leg in run[ 1: ]:
        leg.cost = Cost( amount=0.0 , currency=fare.currency , estimate=False )
        _note( leg , f"Included in the {seller} fare from {first.origin.name}." )
    for leg in run:
        leg.links = list( links )
