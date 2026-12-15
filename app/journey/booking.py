"""Where a ride can be booked: the operator's own shop with the trip filled
in when it takes such links, else its website, and the sites that compare
every operator between two places.

A shop's link needs the city, not the stop: the city comes from Transitous'
reverse geocoder, and FlixBus' and Greyhound's city ids from their shared
public city search. When a lookup fails the link falls back to the
operator's front page, so there is always somewhere to go.
"""
from __future__ import annotations

import functools
import urllib.parse
from dataclasses import dataclass
from datetime import datetime , timedelta , timezone
from zoneinfo import ZoneInfo

from app.journey import links
from app.journey.geo import SourceError , get_json , haversine_m , parse_time
from app.journey.model import Link , Place

FLIX_CITIES = "https://global.api.flixbus.com/search/autocomplete/cities"
FLIX_CITY_MAX_M = 60000   # a city of that name further off is another city

# Operators whose timetable feed gives no usable website, or none to buy from.
HOMES = { "barons": ( "Barons Bus" , "https://www.baronsbus.com/" ) , "amtrak": ( "Amtrak" , "https://www.amtrak.com/" ) ,
          "db fernverkehr": ( "Deutsche Bahn" , "https://www.bahn.com/en" ) }

US_STATES = {
    "Alabama": "AL" , "Alaska": "AK" , "Arizona": "AZ" , "Arkansas": "AR" , "California": "CA" , "Colorado": "CO" , "Connecticut": "CT" ,
    "Delaware": "DE" , "District of Columbia": "DC" , "Florida": "FL" , "Georgia": "GA" , "Hawaii": "HI" , "Idaho": "ID" , "Illinois": "IL" ,
    "Indiana": "IN" , "Iowa": "IA" , "Kansas": "KS" , "Kentucky": "KY" , "Louisiana": "LA" , "Maine": "ME" , "Maryland": "MD" ,
    "Massachusetts": "MA" , "Michigan": "MI" , "Minnesota": "MN" , "Mississippi": "MS" , "Missouri": "MO" , "Montana": "MT" ,
    "Nebraska": "NE" , "Nevada": "NV" , "New Hampshire": "NH" , "New Jersey": "NJ" , "New Mexico": "NM" , "New York": "NY" ,
    "North Carolina": "NC" , "North Dakota": "ND" , "Ohio": "OH" , "Oklahoma": "OK" , "Oregon": "OR" , "Pennsylvania": "PA" ,
    "Rhode Island": "RI" , "South Carolina": "SC" , "South Dakota": "SD" , "Tennessee": "TN" , "Texas": "TX" , "Utah": "UT" ,
    "Vermont": "VT" , "Virginia": "VA" , "Washington": "WA" , "West Virginia": "WV" , "Wisconsin": "WI" , "Wyoming": "WY" ,
}


@dataclass( frozen=True )
class City:
    name: str = ""
    region: str = ""
    country: str = ""
    tz: str = ""


def city_at( url: str , place: Place ) -> City:
    """The city a point is in; an empty City when it cannot be told."""
    if not url:
        return City()
    try:
        return _city( url , round( place.lat , 3 ) , round( place.lon , 3 ) )
    except SourceError:
        return City()


@functools.lru_cache( maxsize=2048 )
def _city( url: str , lat: float , lon: float ) -> City:
    answer = get_json( url.rstrip( "/" ) + "/api/v1/reverse-geocode" , [ ( "place" , f"{lat},{lon}" ) ] , timeout=8.0 )
    for item in answer if isinstance( answer , list ) else []:
        areas = item.get( "areas" ) or []
        country = str( item.get( "country" ) or "" ).upper()
        levels = { int( a.get( "adminLevel" , 0 ) ): a.get( "name" , "" ) for a in areas }
        name = next( ( a.get( "name" , "" ) for a in areas if a.get( "default" ) ) , "" ) or levels.get( 8 , "" )
        # New York City is the one U.S. city above its counties; its boroughs come as the default.
        if country == "US" and levels.get( 5 ):
            name = levels[ 5 ]
        if levels.get( 4 ) == "District of Columbia":
            name = "Washington"
        if name:
            return City( name=name , region=levels.get( 4 , "" ) , country=country , tz=item.get( "tz" ) or "" )
    return City()


def local_day( when: str , place: Place , city: City ) -> str:
    """The date (YYYY-MM-DD) at a place at a moment: the one a shop asks for."""
    moment = parse_time( when ) if when else datetime.now( timezone.utc )
    try:
        return moment.astimezone( ZoneInfo( city.tz ) ).date().isoformat()
    except ( KeyError , ValueError , OSError ):   # no zone, or no zone data on this machine
        return ( moment + timedelta( hours=round( place.lon / 15 ) ) ).date().isoformat()


@functools.lru_cache( maxsize=2048 )
def _flix_city( name: str , lat: float , lon: float ) -> str:
    """FlixBus' and Greyhound's id for a city, or "" when they do not know it."""
    answer = get_json( FLIX_CITIES , { "q": name , "lang": "en" , "flixbus_cities_only": "false" } , timeout=8.0 )
    best = ( FLIX_CITY_MAX_M , "" )
    for item in answer if isinstance( answer , list ) else []:
        spot = item.get( "location" ) or {}
        if item.get( "id" ) and "lat" in spot and "lon" in spot:
            best = min( best , ( haversine_m( ( lat , lon ) , ( spot[ "lat" ] , spot[ "lon" ] ) ) , str( item[ "id" ] ) ) )
    return best[ 1 ]


@dataclass
class Booker:
    """Booking links between two places, the cities looked up once, and only
    for a link that needs them."""

    url: str   # Transitous
    origin: Place
    destination: Place

    @functools.cached_property
    def start( self ) -> City:
        return city_at( self.url , self.origin )

    @functools.cached_property
    def end( self ) -> City:
        return city_at( self.url , self.destination )

    def _flix( self , host: str , label: str , when: str ) -> Link:
        home = Link( label , f"https://{host}/" )
        if not self.start.name or not self.end.name:
            return home
        try:
            from_id = _flix_city( self.start.name , round( self.origin.lat , 2 ) , round( self.origin.lon , 2 ) )
            to_id = _flix_city( self.end.name , round( self.destination.lat , 2 ) , round( self.destination.lon , 2 ) )
        except SourceError:
            return home
        if not from_id or not to_id:
            return home
        year , month , day = local_day( when , self.origin , self.start ).split( "-" )
        query = { "departureCity": from_id , "arrivalCity": to_id , "rideDate": f"{day}.{month}.{year}" , "adult": "1" }
        return Link( label , f"https://{host}/search?" + urllib.parse.urlencode( query ) )

    def operator( self , name: str , when: str , published: list[ Link ] ) -> list[ Link ]:
        """Where one operator sells this ride: its shop filled in when that is
        known, else the pages its timetable feed published."""
        low = name.lower()
        if "greyhound" in low:
            return [ self._flix( "shop.greyhound.com" , "Greyhound" , when ) ]
        if "flixbus" in low or "flixtrain" in low:
            return [ self._flix( "shop.flixbus.com" , "FlixBus" , when ) ]
        for key , ( label , url ) in HOMES.items():
            if key in low:
                return [ Link( label , url ) ]
        return list( published )

    def compare( self , when: str , ferry: bool = False ) -> list[ Link ]:
        """Sites that search every operator between the two places."""
        out = []
        region_from , region_to = US_STATES.get( self.start.region ) , US_STATES.get( self.end.region )
        if self.start.country == self.end.country == "US" and region_from and region_to and self.start.name != self.end.name:
            ends = [ urllib.parse.quote( f"{city.name}, {region}, USA" ) for city , region in ( ( self.start , region_from ) , ( self.end , region_to ) ) ]
            out.append( Link( "Wanderu" , f"https://www.wanderu.com/en-us/depart/{ends[ 0 ]}/{ends[ 1 ]}/{local_day( when , self.origin , self.start )}/" ) )
        spots = [ f"{p.lat:.4f},{p.lon:.4f}" for p in ( self.origin , self.destination ) ]
        out.append( Link( "Rome2Rio" , f"https://www.rome2rio.com/map/{spots[ 0 ]}/{spots[ 1 ]}" ) )
        out.append( Link( "Google Maps" , "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(
            { "api": "1" , "origin": spots[ 0 ] , "destination": spots[ 1 ] , "travelmode": "transit" } ) ) )
        if ferry:
            out.extend( links.ferries( self.origin , self.destination ) )
        return out
