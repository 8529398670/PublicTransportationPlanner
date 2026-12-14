"""Flights, estimated. No free API gives flight schedules, so this finds the
airports with scheduled service near each end (OurAirports, public domain,
in data/airports.csv), estimates the flight from the great-circle distance,
and links to the search sites that have the real times and prices. Every
flight leg says it is an estimate.
"""
from __future__ import annotations

import csv
import functools
from dataclasses import dataclass
from pathlib import Path

from app.journey import fares , links
from app.journey.geo import haversine_m
from app.journey.model import Leg , Place

DATA = Path( __file__ ).parent / "data" / "airports.csv"
CRUISE_MS = 800 / 3.6
TAXI_CLIMB_SECONDS = 40 * 60
CHECK_IN_SECONDS = 90 * 60           # before a domestic flight
CHECK_IN_INTERNATIONAL_SECONDS = 150 * 60
DEPLANE_SECONDS = 30 * 60
DEPLANE_INTERNATIONAL_SECONDS = 60 * 60   # immigration, bags
WORTH_FLYING_M = 350_000             # shorter than this, ground wins nearly everywhere


@dataclass( frozen=True )
class Airport:
    code: str
    name: str
    city: str
    country: str
    lat: float
    lon: float
    large: bool

    def place( self ) -> Place:
        return Place( name=f"{self.name} ({self.code})" , lat=self.lat , lon=self.lon , stop_id=self.code )


@functools.lru_cache( maxsize=1 )
def airports() -> tuple[ Airport , ... ]:
    with DATA.open( newline="" , encoding="utf-8" ) as handle:
        return tuple( Airport( row[ "iata" ] , row[ "name" ] , row[ "city" ] , row[ "country" ] , float( row[ "lat" ] ) ,
                               float( row[ "lon" ] ) , row[ "size" ] == "L" ) for row in csv.DictReader( handle ) )


def near( point: tuple[ float , float ] , * , most: int = 3 , within_m: float = 250_000 ) -> list[ Airport ]:
    """Airports near a point, nearest first, a big one always included when
    one is in reach (small ones have few routes)."""
    found = sorted( ( ( haversine_m( point , ( a.lat , a.lon ) ) , a ) for a in airports() ) , key=lambda pair: pair[ 0 ] )
    found = [ ( d , a ) for d , a in found if d <= within_m ]
    picked = [ a for _d , a in found[ :most ] ]
    big = next( ( a for _d , a in found if a.large ) , None )
    if big and big not in picked:
        picked = picked[ :most - 1 ] + [ big ]
    return picked


def country_near( point: tuple[ float , float ] ) -> str:
    """The country of the nearest airport: an offline guess at the country a
    point is in, for when the reverse geocoder has no answer."""
    nearest = min( airports() , key=lambda a: haversine_m( point , ( a.lat , a.lon ) ) , default=None )
    return nearest.country if nearest else ""


def by_code( code: str ) -> Airport | None:
    code = code.upper()
    return next( ( a for a in airports() if a.code == code ) , None )


def flight_leg( origin: Airport , destination: Airport , day: str ) -> Leg:
    meters = haversine_m( ( origin.lat , origin.lon ) , ( destination.lat , destination.lon ) )
    seconds = TAXI_CLIMB_SECONDS + meters / CRUISE_MS
    if meters > 1_500_000:
        seconds += 30 * 60    # longer flights rarely go direct; allow for routing
    return Leg(
        mode="flight" , origin=origin.place() , destination=destination.place() , seconds=round( seconds ) , meters=round( meters ) ,
        line=f"{origin.code} to {destination.code}" , source="flights" , scheduled=True , uncertain=True ,
        coords=[ [ origin.lat , origin.lon ] , [ destination.lat , destination.lon ] ] ,
        cost=fares.flight_cost( meters ) , links=links.flights( origin.code , destination.code , day ) ,
        notes="Estimated: check the search sites for real times and fares." ,
    )


def overheads( origin: Airport , destination: Airport ) -> tuple[ float , float ]:
    """Time to allow at the airport before and after the flight."""
    international = origin.country != destination.country
    return ( CHECK_IN_INTERNATIONAL_SECONDS if international else CHECK_IN_SECONDS ,
             DEPLANE_INTERNATIONAL_SECONDS if international else DEPLANE_SECONDS )
