"""Where a ride can be booked: the operator's own shop with the trip filled
in when it takes such links, else its website, and the sites that compare
every operator between two places.

A shop's link needs the city, not the stop: the city comes from Transitous'
reverse geocoder, and FlixBus' and Greyhound's city ids from their shared
public city search. A suburb they do not know by name is sent to the nearest
city on their list. Megabus publishes its cities too. When a lookup fails the
link falls back to the operator's front page, so there is always somewhere to
go.

Amtrak and Deutsche Bahn stay on their front pages: Amtrak's terms allow links
to nothing else, and Deutsche Bahn's links need station ids from a search that
refuses programs.
"""
from __future__ import annotations

import functools
import re
import urllib.parse
from dataclasses import dataclass
from datetime import datetime , timedelta , timezone
from zoneinfo import ZoneInfo

from app.journey import fares as rates , links
from app.journey.geo import SourceError , get_json , haversine_m , parse_time
from app.journey.model import Link , Place
from app.live import coaches

FLIX_CITIES = "https://global.api.flixbus.com/search/autocomplete/cities"
FLIX_LIST = "https://global.api.flixbus.com/cms/cities"
MEGABUS = "https://us.megabus.com/journey-planner"
CITY_MAX_M = 60000        # a city of that name further off is another city
LONG_M = 60000            # coach shops are offered unasked from this far apart

GREYHOUND_COUNTRIES = { "US" , "CA" , "MX" }   # FlixBus sells there under Greyhound's name as well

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


def is_flix( operator: str ) -> bool:
    """Whether FlixBus' and Greyhound's shop sells an operator's rides."""
    low = operator.lower()
    return "greyhound" in low or "flixbus" in low or "flixtrain" in low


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
        if country == "US":
            name = re.sub( r"^(City|Town|Village|Township) of " , "" , name )
        if name:
            return City( name=name , region=levels.get( 4 , "" ) , country=country , tz=item.get( "tz" ) or "" )
    return City()


Listed = tuple[ str , float , float , str ]   # a shop's city: name, lat, lon, id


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
    return _pick( tuple( ( str( item.get( "name" ) or "" ) , item[ "location" ][ "lat" ] , item[ "location" ][ "lon" ] , str( item[ "id" ] ) )
                         for item in ( answer if isinstance( answer , list ) else [] ) if item.get( "id" ) and item.get( "location" ) ) , name , lat , lon )


def _pick( cities: tuple[ Listed , ... ] , name: str , lat: float , lon: float ) -> str:
    """The id of the listed city of that name near a point, else of the
    nearest one, or "" when there is none in reach. The name comes first: the
    middle of West New York is closer to Manhattan's bus station than the
    middle of New York is."""
    near = [ ( haversine_m( ( lat , lon ) , ( c[ 1 ] , c[ 2 ] ) ) , c ) for c in cities ]
    near = [ ( far , c ) for far , c in near if far < CITY_MAX_M ]
    named = [ ( far , c ) for far , c in near if c[ 0 ].split( "," )[ 0 ].strip().lower() == name.lower() ]
    best = min( named or near , default=None )
    return best[ 1 ][ 3 ] if best else ""


@functools.lru_cache( maxsize=256 )
def _flix_list( country: str ) -> tuple[ Listed , ... ]:
    """Every city FlixBus and Greyhound serve in a country."""
    answer = get_json( FLIX_LIST , { "language": "en" , "country": country , "limit": "9999" } , timeout=8.0 )
    rows = answer.get( "result" ) if isinstance( answer , dict ) else None
    return tuple( ( str( r.get( "name" ) or "" ) , r[ "location" ][ "lat" ] , r[ "location" ][ "lon" ] , str( r[ "uuid" ] ) )
                  for r in rows or [] if r.get( "uuid" ) and r.get( "location" ) )


@functools.lru_cache( maxsize=1024 )
def _megabus_list( origin_id: str = "" ) -> tuple[ Listed , ... ]:
    """The cities Megabus sells from, or those it sells to from one of them."""
    if origin_id:
        answer = get_json( MEGABUS + "/api/destination-cities" , { "originCityId": origin_id } , timeout=8.0 )
    else:
        answer = get_json( MEGABUS + "/api/origin-cities" , timeout=8.0 )
    rows = answer.get( "cities" ) if isinstance( answer , dict ) else None
    # Cities it has withdrawn stay on the list as "XXX Name".
    return tuple( ( str( r.get( "name" ) or "" ) , r[ "latitude" ] , r[ "longitude" ] , str( r[ "id" ] ) )
                  for r in rows or [] if r.get( "id" ) and r.get( "latitude" ) and r.get( "longitude" ) and not str( r.get( "name" ) ).startswith( "XXX" ) )


@dataclass
class Booker:
    """Booking links between two places, the cities looked up once, and only
    for a link that needs them."""

    url: str   # Transitous
    origin: Place
    destination: Place
    priced: bool = False   # whether to look up the coach shops' fares

    @functools.cached_property
    def start( self ) -> City:
        return city_at( self.url , self.origin )

    @functools.cached_property
    def end( self ) -> City:
        return city_at( self.url , self.destination )

    @functools.cached_property
    def _flix_ids( self ) -> tuple[ str , str ] | None:
        """The shop's ids for the two cities; None unless it has both."""
        ids = []
        for city , place in ( ( self.start , self.origin ) , ( self.end , self.destination ) ):
            if not city.name:
                return None
            spot = ( round( place.lat , 2 ) , round( place.lon , 2 ) )
            try:
                found = _flix_city( city.name , *spot )
                if not found and city.country:
                    found = _pick( _flix_list( city.country ) , city.name , *spot )
            except SourceError:
                return None
            if not found:
                return None
            ids.append( found )
        return ( ids[ 0 ] , ids[ 1 ] ) if ids[ 0 ] != ids[ 1 ] else None

    def _flix( self , host: str , label: str , when: str ) -> Link:
        if not self._flix_ids:
            return Link( label , f"https://{host}/" )
        year , month , day = local_day( when , self.origin , self.start ).split( "-" )
        query = { "departureCity": self._flix_ids[ 0 ] , "arrivalCity": self._flix_ids[ 1 ] , "rideDate": f"{day}.{month}.{year}" , "adult": "1" }
        return Link( label , f"https://{host}/search?" + urllib.parse.urlencode( query ) )

    @property
    def flix_name( self ) -> str:
        return "Greyhound" if self.start.country in GREYHOUND_COUNTRIES else "FlixBus"

    def day( self , when: str ) -> str:
        return local_day( when , self.origin , self.start )

    def fares( self , when: str ) -> list[ coaches.CoachFare ]:
        """Greyhound's or FlixBus' departures that day, with their fares; []
        when they do not serve both cities. Raises SourceError."""
        day = self.day( when )
        if not self._flix_ids or day < local_day( "" , self.origin , self.start ):
            return []
        return coaches.search( *self._flix_ids , day , rates.country( self.start.country )[ 0 ] )

    def cheapest( self , when: str ) -> coaches.CoachFare | None:
        """The lowest of them leaving that very day. Raises SourceError."""
        day = self.day( when )
        return min( ( fare for fare in self.fares( when ) if fare.on_sale and fare.depart[ :10 ] == day ) , key=lambda fare: fare.amount , default=None )

    def _from( self , when: str ) -> str:
        """That fare as words for a link, "" when not known."""
        try:
            low = self.cheapest( when ) if self.priced else None
        except SourceError:
            return ""
        return f" (from {low.amount:.2f} {low.currency})" if low else ""

    def _megabus( self , when: str ) -> Link | None:
        """Megabus' results for the trip; None where it does not sell it."""
        if not self.start.name or not self.end.name or not { self.start.country , self.end.country } <= { "US" , "CA" }:
            return None
        try:
            from_id = _pick( _megabus_list() , self.start.name , self.origin.lat , self.origin.lon )
            to_id = _pick( _megabus_list( from_id ) , self.end.name , self.destination.lat , self.destination.lon ) if from_id else ""
        except SourceError:
            return None
        if not to_id or to_id == from_id:
            return None
        # Its page shows nothing unless every kind of traveller is counted.
        query = { "days": "1" , "concessionCount": "0" , "departureDate": local_day( when , self.origin , self.start ) , "destinationId": to_id ,
                  "inboundOtherDisabilityCount": "0" , "inboundPcaCount": "0" , "inboundWheelchairSeated": "0" , "nusCount": "0" , "originId": from_id ,
                  "otherDisabilityCount": "0" , "pcaCount": "0" , "totalPassengers": "1" , "wheelchairSeated": "0" }
        return Link( "Megabus" , f"{MEGABUS}/journeys?" + urllib.parse.urlencode( query ) )

    def _us_names( self ) -> list[ str ]:
        """Both cities as "Dayton, OH", or [] unless both are in the U.S."""
        names = [ f"{city.name}, {US_STATES[ city.region ]}" for city in ( self.start , self.end ) if city.country == "US" and city.name and city.region in US_STATES ]
        return names if len( names ) == 2 and names[ 0 ] != names[ 1 ] else []

    def _ourbus( self , when: str ) -> Link:
        names = self._us_names()
        if not names:
            return Link( "OurBus" , "https://www.ourbus.com/" )
        year , month , day = local_day( when , self.origin , self.start ).split( "-" )
        query = { "origin": names[ 0 ] , "destination": names[ 1 ] , "departure_date": f"{month}/{day}/{year}" , "adult": "1" }
        return Link( "OurBus" , "https://www.ourbus.com/routes?" + urllib.parse.urlencode( query ) )

    def _coach_shops( self , when: str , booked: list[ Link ] ) -> list[ Link ]:
        """The coach companies that sell between the two cities, whether or
        not the timetables have their buses. booked is already on offer."""
        if haversine_m( self.origin.point() , self.destination.point() ) < LONG_M:
            return []
        have = { link.label for link in booked }
        out = []
        if not have & { "Greyhound" , "FlixBus" } and self._flix_ids:
            label = self.flix_name + self._from( when )
            out.append( self._flix( "shop.greyhound.com" if self.flix_name == "Greyhound" else "shop.flixbus.com" , label , when ) )
        megabus = None if "Megabus" in have else self._megabus( when )
        if megabus:
            out.append( megabus )
        return out

    def operator( self , name: str , when: str , published: list[ Link ] ) -> list[ Link ]:
        """Where one operator sells this ride: its shop filled in when that is
        known, else the pages its timetable feed published."""
        low = name.lower()
        if "greyhound" in low:
            return [ self._flix( "shop.greyhound.com" , "Greyhound" , when ) ]
        if "flixbus" in low or "flixtrain" in low:
            return [ self._flix( "shop.flixbus.com" , "FlixBus" , when ) ]
        if "megabus" in low:
            return [ self._megabus( when ) or Link( "Megabus" , "https://us.megabus.com/" ) ] if self.start.country in ( "US" , "CA" ) else list( published )
        if "ourbus" in low:
            return [ self._ourbus( when ) ]
        for key , ( label , url ) in HOMES.items():
            if key in low:
                return [ Link( label , url ) ]
        return list( published )

    def compare( self , when: str , ferry: bool = False , booked: list[ Link ] | None = None ) -> list[ Link ]:
        """Sites that search every operator between the two places, and the
        coach companies that sell there. booked is already on offer."""
        out = self._coach_shops( when , booked or [] )
        names = self._us_names()
        if names:
            ends = [ urllib.parse.quote( f"{name}, USA" ) for name in names ]
            out.append( Link( "Wanderu" , f"https://www.wanderu.com/en-us/depart/{ends[ 0 ]}/{ends[ 1 ]}/{local_day( when , self.origin , self.start )}/" ) )
        spots = [ f"{p.lat:.4f},{p.lon:.4f}" for p in ( self.origin , self.destination ) ]
        out.append( Link( "Rome2Rio" , f"https://www.rome2rio.com/map/{spots[ 0 ]}/{spots[ 1 ]}" ) )
        out.append( Link( "Google Maps" , "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(
            { "api": "1" , "origin": spots[ 0 ] , "destination": spots[ 1 ] , "travelmode": "transit" } ) ) )
        if ferry:
            out.extend( links.ferries( self.origin , self.destination ) )
        return out
