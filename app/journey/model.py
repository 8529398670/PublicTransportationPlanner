"""The shapes every journey source returns: places, legs and itineraries.

Every source (Transitous, HERE, Google, the road engines, flights, manual
legs) turns its own answer into these, so the composer can rank, chain and
re-price them the same way whoever planned them.

Modes are this app's own words, not any one engine's. MODES says which
family each belongs to: transit (scheduled), hail (a car-like ride you wave
down or book), self (you drive or ride it), walk, flight and water.
"""
from __future__ import annotations

from dataclasses import asdict , dataclass , field
from typing import Any

TRANSIT , HAIL , SELF , WALK , FLIGHT , WATER = "transit" , "hail" , "self" , "walk" , "flight" , "water"

# mode -> family
MODES: dict[ str , str ] = {
    "walk": WALK ,
    "bike": SELF ,
    "scooter": SELF ,
    "rental_bike": SELF ,
    "car": SELF ,
    "rental_car": SELF ,
    "taxi": HAIL ,
    "rideshare": HAIL ,
    "tuk_tuk": HAIL ,
    "moto_taxi": HAIL ,
    "shared_taxi": HAIL ,
    "hitch": HAIL ,
    "bus": TRANSIT ,
    "coach": TRANSIT ,
    "rail": TRANSIT ,
    "high_speed_rail": TRANSIT ,
    "long_distance_rail": TRANSIT ,
    "night_rail": TRANSIT ,
    "subway": TRANSIT ,
    "tram": TRANSIT ,
    "cable": TRANSIT ,
    "on_demand": TRANSIT ,
    "ferry": WATER ,
    "boat": WATER ,
    "cruise": WATER ,
    "flight": FLIGHT ,
    "other": HAIL ,
}

# Ways to cover a gap on roads, in the order offered when nobody says.
HAIL_MODES = ( "taxi" , "rideshare" , "tuk_tuk" , "moto_taxi" , "shared_taxi" , "rental_car" , "car" , "hitch" , "other" )


def family( mode: str ) -> str:
    return MODES.get( mode , HAIL )


@dataclass
class Place:
    name: str
    lat: float
    lon: float
    stop_id: str = ""

    def point( self ) -> tuple[ float , float ]:
        return ( self.lat , self.lon )


@dataclass
class Cost:
    amount: float
    currency: str
    estimate: bool = True
    cash: bool = False


@dataclass
class Link:
    label: str
    url: str


@dataclass
class Option:
    """Another way to ride the same hail leg, priced, so the screen can
    switch a taxi to a tuk-tuk without planning again."""

    mode: str
    seconds: float
    cost: Cost | None = None
    links: list[ Link ] = field( default_factory=list )


@dataclass
class Live:
    """What is happening to a ride right now, from a live feed."""

    state: str                          # on_time, late, early, cancelled, scheduled (no live data yet)
    delay_minutes: float | None = None  # + late, - early
    source: str = ""                    # transitous, amtraker, aerodatabox, aviationstack
    updated: str = ""                   # ISO 8601, when the feed said so
    note: str = ""


def live_state( delay_minutes: float | None , cancelled: bool = False ) -> str:
    if cancelled:
        return "cancelled"
    if delay_minutes is None:
        return "scheduled"
    if delay_minutes >= 3:
        return "late"
    if delay_minutes <= -3:
        return "early"
    return "on_time"


@dataclass
class Leg:
    mode: str
    origin: Place
    destination: Place
    seconds: float
    meters: float = 0.0
    start: str = ""            # ISO 8601 UTC, empty when the leg is not on a timetable
    end: str = ""
    line: str = ""             # route short name, flight number
    operator: str = ""
    headsign: str = ""
    source: str = ""           # which engine planned it
    coords: list[ list[ float ] ] = field( default_factory=list )  # [ [ lat , lon ] , ... ]
    cost: Cost | None = None
    uncertain: bool = False    # a guess: straight lines, estimated schedules
    locked: bool = False       # fixed by the person, planned around
    scheduled: bool = False    # departs at a set time (transit, flights)
    links: list[ Link ] = field( default_factory=list )
    options: list[ Option ] = field( default_factory=list )
    notes: str = ""
    wait_before: float = 0.0   # time to allow before it starts: check-in, waiting for a ride
    number: str = ""            # train, bus or flight number (tripShortName, AA123)
    live: Live | None = None   # delays and cancellations from a live feed

    @property
    def family( self ) -> str:
        return family( self.mode )


@dataclass
class Itinerary:
    legs: list[ Leg ]
    sources: list[ str ] = field( default_factory=list )
    warnings: list[ str ] = field( default_factory=list )

    @property
    def seconds( self ) -> float:
        from app.journey.geo import parse_time
        if self.legs and self.legs[ 0 ].start and self.legs[ -1 ].end:
            return ( parse_time( self.legs[ -1 ].end ) - parse_time( self.legs[ 0 ].start ) ).total_seconds()
        return sum( leg.seconds + leg.wait_before for leg in self.legs )

    @property
    def waiting( self ) -> float:
        """Time spent between timed legs (a transfer, waiting for a ferry)."""
        from app.journey.geo import parse_time
        total = 0.0
        for before , after in zip( self.legs , self.legs[ 1: ] ):
            if before.end and after.start:
                gap = ( parse_time( after.start ) - parse_time( before.end ) ).total_seconds()
                total += max( 0.0 , gap )
        return total

    @property
    def transfers( self ) -> int:
        rides = [ leg for leg in self.legs if leg.family != WALK ]
        return max( 0 , len( rides ) - 1 )

    def seconds_in( self , *families: str ) -> float:
        return sum( leg.seconds for leg in self.legs if leg.family in families )

    @property
    def uncertain_seconds( self ) -> float:
        return sum( leg.seconds for leg in self.legs if leg.uncertain )

    def costs( self ) -> dict[ str , float ]:
        out: dict[ str , float ] = {}
        for leg in self.legs:
            if leg.cost:
                out[ leg.cost.currency ] = round( out.get( leg.cost.currency , 0.0 ) + leg.cost.amount , 2 )
        return out

    def signature( self ) -> tuple:
        """What makes two itineraries the same trip, for removing copies."""
        return tuple( ( leg.mode , leg.line , ( leg.start or "" )[ :16 ] , round( leg.destination.lat , 3 ) , round( leg.destination.lon , 3 ) )
                      for leg in self.legs if leg.family != WALK )

    def to_dict( self ) -> dict[ str , Any ]:
        legs = [ asdict( leg ) | { "family": leg.family } for leg in self.legs ]
        return {
            "legs": legs ,
            "seconds": round( self.seconds ) ,
            "waiting_seconds": round( self.waiting ) ,
            "transfers": self.transfers ,
            "walk_seconds": round( self.seconds_in( WALK ) ) ,
            "hail_seconds": round( self.seconds_in( HAIL ) ) ,
            "uncertain_seconds": round( self.uncertain_seconds ) ,
            "costs": self.costs() ,
            "cash": any( leg.cost and leg.cost.cash for leg in self.legs ) ,
            "start": next( ( leg.start for leg in self.legs if leg.start ) , "" ) ,
            "end": next( ( leg.end for leg in reversed( self.legs ) if leg.end ) , "" ) ,
            "sources": self.sources ,
            "warnings": self.warnings ,
        }
