"""Transitous (https://transitous.org): the free, community-run MOTIS 2
service over the world's open timetables (GTFS): trains, buses, coaches,
metros, trams, ferries, and shared bikes and scooters (GBFS). No key.

It is also how a trip gets back onto the network: a CAR first or last mile
lets MOTIS pick the station worth driving to, and the composer turns that
car into a taxi, a tuk-tuk or whatever the person hails.

Usage policy: an identifying User-Agent and light use; answers are cached.
"""
from __future__ import annotations

from typing import Any

from app.journey.geo import SourceError , decode_polyline , get_json , now_iso , parse_time , thin
from app.journey.model import Itinerary , Leg , Link , Live , Place , live_state

ID = "transitous"
NAME = "Transitous"
DEFAULT_URL = "https://api.transitous.org"

# Their mode -> ours.
FROM_MOTIS: dict[ str , str ] = {
    "WALK": "walk" , "BIKE": "bike" , "RENTAL": "scooter" , "CAR": "car" , "CAR_PARKING": "car" ,
    "ODM": "on_demand" , "FLEX": "on_demand" ,
    "TRAM": "tram" , "SUBWAY": "subway" , "METRO": "subway" , "FERRY": "ferry" , "AIRPLANE": "flight" ,
    "BUS": "bus" , "COACH": "coach" , "RAIL": "rail" , "REGIONAL_RAIL": "rail" , "REGIONAL_FAST_RAIL": "rail" ,
    "SUBURBAN": "rail" , "HIGHSPEED_RAIL": "high_speed_rail" , "LONG_DISTANCE": "long_distance_rail" ,
    "NIGHT_RAIL": "night_rail" , "CABLE_CAR": "cable" , "FUNICULAR": "cable" , "AERIAL_LIFT": "cable" , "OTHER": "other" ,
}

# Ours -> the transit modes to ask for.
TO_MOTIS: dict[ str , tuple[ str , ... ] ] = {
    "bus": ( "BUS" , ) , "coach": ( "COACH" , ) , "rail": ( "RAIL" , "REGIONAL_RAIL" , "REGIONAL_FAST_RAIL" , "SUBURBAN" ) ,
    "high_speed_rail": ( "HIGHSPEED_RAIL" , ) , "long_distance_rail": ( "LONG_DISTANCE" , ) , "night_rail": ( "NIGHT_RAIL" , ) ,
    "subway": ( "SUBWAY" , "METRO" ) , "tram": ( "TRAM" , ) , "cable": ( "CABLE_CAR" , "FUNICULAR" , "AERIAL_LIFT" ) ,
    "ferry": ( "FERRY" , ) , "flight": ( "AIRPLANE" , ) , "other": ( "OTHER" , ) ,
}


def _place( raw: dict[ str , Any ] , fallback: Place ) -> Place:
    name = raw.get( "name" ) or ""
    if name in ( "START" , "END" , "" ):
        return fallback
    return Place( name=name , lat=float( raw.get( "lat" , fallback.lat ) ) , lon=float( raw.get( "lon" , fallback.lon ) ) ,
                  stop_id=raw.get( "stopId" , "" ) )


def _leg( raw: dict[ str , Any ] , origin: Place , destination: Place ) -> Leg:
    mode = FROM_MOTIS.get( raw.get( "mode" , "" ) , "other" )
    rental = raw.get( "rental" ) or {}
    if mode == "scooter" and "BICYCLE" in str( rental.get( "formFactor" , "" ) ):
        mode = "rental_bike"
    geometry = raw.get( "legGeometry" ) or {}
    coords = thin( decode_polyline( geometry.get( "points" , "" ) , int( geometry.get( "precision" , 7 ) ) ) ) if geometry.get( "points" ) else []
    line = raw.get( "routeShortName" ) or raw.get( "displayName" ) or ""
    live = None
    timed = mode not in ( "walk" , "bike" , "car" , "scooter" , "rental_bike" )
    if timed and ( raw.get( "realTime" ) or raw.get( "cancelled" ) ):
        delay = None
        if raw.get( "realTime" ) and raw.get( "startTime" ) and raw.get( "scheduledStartTime" ):
            delay = round( ( parse_time( raw[ "startTime" ] ) - parse_time( raw[ "scheduledStartTime" ] ) ).total_seconds() / 60 , 1 )
        live = Live( state=live_state( delay , bool( raw.get( "cancelled" ) ) ) , delay_minutes=delay , source=ID , updated=now_iso() )
    links = []
    if timed and raw.get( "agencyFareUrl" ):
        links.append( Link( label=f"Fares: {raw.get( 'agencyName' ) or 'operator'}" , url=raw[ "agencyFareUrl" ] ) )
    site = raw.get( "agencyUrl" ) or ""
    if timed and site.startswith( "http" ) and "//example." not in site and site != raw.get( "agencyFareUrl" ):
        links.append( Link( label=raw.get( "agencyName" ) or "Operator" , url=site ) )
    return Leg(
        mode=mode ,
        origin=_place( raw.get( "from" , {} ) , origin ) ,
        destination=_place( raw.get( "to" , {} ) , destination ) ,
        seconds=float( raw.get( "duration" , 0 ) ) ,
        meters=float( raw.get( "distance" ) or 0 ) ,
        start=raw.get( "startTime" , "" ) ,
        end=raw.get( "endTime" , "" ) ,
        line=line ,
        operator=raw.get( "agencyName" ) or rental.get( "systemName" ) or "" ,
        headsign=raw.get( "headsign" ) or "" ,
        source=ID ,
        coords=coords ,
        scheduled=bool( raw.get( "scheduled" ) ) and timed ,
        number=str( raw.get( "tripShortName" ) or "" ) if timed else "" ,
        live=live , links=links ,
    )


def plan( base_url: str , origin: Place , destination: Place , * , when: str = "" , arrive_by: bool = False ,
          transit_modes: list[ str ] | None = None , car_access: bool = True , rental_access: bool = False ,
          max_access_seconds: int = 3600 , max_walk_seconds: int = 1200 , count: int = 5 ,
          window_seconds: int = 0 , timeout: float = 25.0 ) -> list[ Itinerary ]:
    """Itineraries from origin to destination, soonest first: at least count
    of them, and every one leaving within window_seconds when that is given."""
    access = [ "WALK" ] + ( [ "CAR" ] if car_access else [] ) + ( [ "RENTAL" ] if rental_access else [] )
    params: list[ tuple[ str , Any ] ] = [
        ( "fromPlace" , f"{origin.lat:.6f},{origin.lon:.6f}" ) ,
        ( "toPlace" , f"{destination.lat:.6f},{destination.lon:.6f}" ) ,
        ( "numItineraries" , count ) ,
        ( "preTransitModes" , "," . join( access ) ) ,
        ( "postTransitModes" , "," . join( access ) ) ,
        ( "maxPreTransitTime" , max( max_access_seconds , max_walk_seconds ) ) ,
        ( "maxPostTransitTime" , max( max_access_seconds , max_walk_seconds ) ) ,
        ( "detailedTransfers" , "false" ) ,
    ]
    if when:
        params.append( ( "time" , when ) )
    if window_seconds:
        params.append( ( "searchWindow" , window_seconds ) )
    if arrive_by:
        params.append( ( "arriveBy" , "true" ) )
    if transit_modes:
        wanted = sorted( { m for mode in transit_modes for m in TO_MOTIS.get( mode , () ) } )
        if not wanted:
            return []
        params.append( ( "transitModes" , "," . join( wanted ) ) )
    answer = get_json( base_url.rstrip( "/" ) + "/api/v1/plan" , params , timeout=timeout )
    if not isinstance( answer , dict ) or "itineraries" not in answer:
        raise SourceError( str( ( answer or {} ).get( "error" , "unexpected answer" ) )[ :200 ] if isinstance( answer , dict ) else "unexpected answer" )
    out = []
    for raw in answer.get( "itineraries" , [] ):
        legs = [ _leg( leg , origin , destination ) for leg in raw.get( "legs" , [] ) ]
        legs = [ leg for leg in legs if leg.seconds > 0 or leg.family != "walk" ]
        if legs:
            out.append( Itinerary( legs=legs , sources=[ ID ] ) )
    return out


def stops_near( base_url: str , lat: float , lon: float , radius_deg: float = 0.05 , timeout: float = 15.0 ) -> list[ dict[ str , Any ] ]:
    """Stops in a box round a point: name, lat, lon, modes, importance."""
    params = [ ( "min" , f"{lat - radius_deg:.5f},{lon - radius_deg:.5f}" ) , ( "max" , f"{lat + radius_deg:.5f},{lon + radius_deg:.5f}" ) ]
    answer = get_json( base_url.rstrip( "/" ) + "/api/v1/map/stops" , params , timeout=timeout )
    return answer if isinstance( answer , list ) else []


def geocode( base_url: str , text: str , near: tuple[ float , float ] | None = None , timeout: float = 10.0 ) -> list[ dict[ str , Any ] ]:
    params: list[ tuple[ str , Any ] ] = [ ( "text" , text ) ]
    if near:
        params.append( ( "place" , f"{near[ 0 ]:.5f},{near[ 1 ]:.5f}" ) )
    answer = get_json( base_url.rstrip( "/" ) + "/api/v1/geocode" , params , timeout=timeout )
    return answer if isinstance( answer , list ) else []


def country_at( base_url: str , lat: float , lon: float , timeout: float = 8.0 ) -> str:
    """The ISO country code at a point, or "" when it cannot tell."""
    try:
        answer = get_json( base_url.rstrip( "/" ) + "/api/v1/reverse-geocode" , [ ( "place" , f"{lat:.3f},{lon:.3f}" ) ] , timeout=timeout )
    except SourceError:
        return ""
    for item in answer if isinstance( answer , list ) else []:
        if item.get( "country" ):
            return str( item[ "country" ] ).upper()
    return ""
