"""Road legs: any ride on streets that no timetable covers -- a taxi, a
rideshare, a tuk-tuk, a moto-taxi, a shared taxi, a rental or your own car,
a hitch, a scooter, a walk.

The drive itself (time, distance, line) comes from the road engines
(app/roads: OSRM, Valhalla and the keyed ones) when any answers; otherwise it
is a straight line times a detour factor at a typical speed, and the leg says
it is a guess. Each mode then gets its own time (a tuk-tuk is slower than a
taxi, a moto-taxi a bit quicker, everyone waits for a ride) and its own fare
from app/journey/fares.py, and the leg carries the other ways to ride it as
priced options.
"""
from __future__ import annotations

from dataclasses import dataclass , field
from typing import Any , Callable

from app.journey import fares , links
from app.journey.geo import haversine_m
from app.journey.model import Leg , Link , Option , Place , family , HAIL , SELF , WALK

DETOUR = 1.35            # road distance over straight-line distance, when we have no road engine
GUESS_SPEED_MS = 40 / 3.6  # mixed town and country driving

# A road engine: ( origin , destination ) -> ( seconds , meters , [ [ lat , lon ] , ... ] , engine name ) or None.
Drive = Callable[ [ Place , Place ] , tuple[ float , float , list[ list[ float ] ] , str ] | None ]


@dataclass
class RoadContext:
    drive: Drive | None = None
    country: Callable[ [ float , float ] , str ] = lambda lat , lon: ""
    overrides: dict[ str , Any ] = field( default_factory=dict )   # country code -> fares overrides
    day: str = ""


def _base_drive( ctx: RoadContext , origin: Place , destination: Place ) -> tuple[ float , float , list[ list[ float ] ] , str , bool ]:
    """seconds, meters, line, source, uncertain."""
    if ctx.drive is not None:
        try:
            found = ctx.drive( origin , destination )
        except Exception:  # noqa: BLE001 -- a road engine failing only means we guess
            found = None
        if found:
            seconds , meters , coords , name = found
            return seconds , meters , coords , name , False
    meters = haversine_m( origin.point() , destination.point() ) * DETOUR
    return meters / GUESS_SPEED_MS , meters , [ [ origin.lat , origin.lon ] , [ destination.lat , destination.lon ] ] , "estimate" , True


def mode_seconds( mode: str , drive_seconds: float , meters: float ) -> float:
    if mode == "walk":
        return meters / 1.35
    if mode in ( "bike" , "rental_bike" ):
        return meters / 4.5
    if mode == "scooter":
        return meters / 5.5
    return drive_seconds / fares.SPEED.get( mode , 1.0 ) + fares.WAIT_SECONDS.get( mode , 0.0 )


def leg( ctx: RoadContext , origin: Place , destination: Place , mode: str , * , choices: tuple[ str , ... ] = () ,
         source_hint: str = "" ) -> Leg:
    """One road leg in the given mode, with priced options for each of choices."""
    drive_seconds , meters , coords , source , uncertain = _base_drive( ctx , origin , destination )
    code = ctx.country( origin.lat , origin.lon ) if ctx.country else ""
    currency_overrides = ctx.overrides.get( code ) if code else None
    _currency , _rates , apps , _hail = fares.country( code )

    basis: dict[ str , str ] = {}

    def priced( name: str ) -> tuple[ float , Any , list[ Link ] ]:
        seconds = mode_seconds( name , drive_seconds , meters )
        cost , where = fares.taxi_price( name , meters , seconds , origin.point() , destination.point() , code , currency_overrides )
        if where:
            basis[ name ] = where
        out_links: list[ Link ] = []
        if name == "rideshare":
            out_links = [ found for found in ( links.rideshare( app , origin , destination ) for app in apps ) if found ]
        elif name == "rental_car":
            out_links = links.rental_cars( origin , ctx.day )
        return seconds , cost , out_links

    seconds , cost , main_links = priced( mode )
    options = []
    for name in choices:
        if name != mode:
            other_seconds , other_cost , other_links = priced( name )
            options.append( Option( mode=name , seconds=round( other_seconds ) , cost=other_cost , links=other_links ) )
    travel = "walking" if mode == "walk" else "cycling" if mode in ( "bike" , "rental_bike" , "scooter" ) else "driving"
    main_links = main_links + [ links.maps_directions( origin , destination , travel ) ]
    notes = ""
    if family( mode ) == HAIL and apps and mode == "rideshare":
        notes = "Apps here: " + ", " . join( apps )
    if basis.get( "taxi" ):
        notes = ( notes + " " if notes else "" ) + ( basis[ "taxi" ] if mode == "taxi" else "Taxi: " + basis[ "taxi" ] )
    return Leg(
        mode=mode , origin=origin , destination=destination , seconds=round( seconds ) , meters=round( meters ) ,
        source=source_hint or source , coords=coords , cost=cost , uncertain=uncertain or family( mode ) == HAIL and mode not in ( "taxi" , "rideshare" ) ,
        links=main_links , options=options , notes=notes ,
    )


def hail_choices( allowed: list[ str ] , code: str ) -> tuple[ str , ... ]:
    """The ride modes worth offering at a place: what the person allows, in
    their order, keeping the informal ones only where they are common or the
    person asked for them by name."""
    _currency , _rates , _apps , common = fares.country( code )
    out = [ mode for mode in allowed if family( mode ) in ( HAIL , SELF ) and mode not in ( "bike" , "scooter" , "rental_bike" ) ]
    return tuple( out ) or ( "taxi" , ) + tuple( common )


def default_hail( modes: list[ str ] , code: str ) -> tuple[ str , ... ]:
    """What to offer when the person has not said: taxi and rideshare, the
    rides common there (tuk-tuks, moto-taxis...), then a rental car. Their own
    car only when it is the one road mode they allow."""
    _currency , _rates , _apps , common = fares.country( code )
    wanted = [ "taxi" , "rideshare" , *common , "rental_car" ]
    out = tuple( dict.fromkeys( mode for mode in wanted if mode in modes ) )
    if out:
        return out
    return ( "car" , ) if "car" in modes else ( "taxi" , )


def relabel( ctx: RoadContext , car_leg: Leg , hail: tuple[ str , ... ] ) -> Leg:
    """A CAR first or last mile from a transit planner, as the ride the
    person would actually take, keeping the planner's own line and times."""
    if not hail:
        return car_leg
    mode = hail[ 0 ]
    code = ctx.country( car_leg.origin.lat , car_leg.origin.lon ) if ctx.country else ""
    currency_overrides = ctx.overrides.get( code ) if code else None
    _currency , _rates , apps , _common = fares.country( code )
    options = []
    where = ""
    for name in hail:
        seconds = mode_seconds( name , car_leg.seconds , car_leg.meters )
        cost , source_note = fares.taxi_price( name , car_leg.meters , seconds , car_leg.origin.point() , car_leg.destination.point() , code , currency_overrides )
        if source_note:
            where = source_note if name == hail[ 0 ] else where or "Taxi: " + source_note
        option_links = [ found for found in ( links.rideshare( app , car_leg.origin , car_leg.destination ) for app in apps ) if found ] if name == "rideshare" else []
        options.append( Option( mode=name , seconds=round( seconds ) , cost=cost , links=option_links ) )
    first = options[ 0 ]
    car_leg.mode = mode
    car_leg.cost = first.cost
    car_leg.links = first.links + [ links.maps_directions( car_leg.origin , car_leg.destination ) ]
    car_leg.options = options[ 1: ]
    car_leg.uncertain = mode not in ( "taxi" , "rideshare" , "car" , "rental_car" )
    # The planner timed a car with no wait; a hailed ride needs both its own
    # pace and the wait, so the leg starts earlier than the planner said.
    extra = max( 0.0 , first.seconds - car_leg.seconds )
    car_leg.seconds = first.seconds
    car_leg.notes = ( car_leg.notes + " " if car_leg.notes else "" ) + ( f"Allow {round( extra / 60 )} min more than a private car." if extra >= 60 else "" )
    if where:
        car_leg.notes = ( car_leg.notes + " " if car_leg.notes else "" ) + where
    return car_leg


def walk_leg( origin: Place , destination: Place ) -> Leg:
    meters = haversine_m( origin.point() , destination.point() ) * 1.25
    return Leg( mode="walk" , origin=origin , destination=destination , seconds=round( meters / 1.35 ) , meters=round( meters ) ,
                source="estimate" , coords=[ [ origin.lat , origin.lon ] , [ destination.lat , destination.lon ] ] ,
                uncertain=True )


def is_road( mode: str ) -> bool:
    return family( mode ) in ( HAIL , SELF , WALK )
