"""HERE Public Transit API v8 (https://www.here.com/docs/bundle/public-transit-api-developer-guide):
timetables in many countries Transitous lacks. Uses the HERE key from the
road engines' keys.
"""
from __future__ import annotations

from typing import Any

from app.journey.geo import SourceError , get_json , thin
from app.journey.model import Itinerary , Leg , Place

ID = "here_transit"
NAME = "HERE Transit"
URL = "https://transit.router.hereapi.com/v8/routes"

MODES: dict[ str , str ] = {
    "highSpeedTrain": "high_speed_rail" , "intercityTrain": "long_distance_rail" , "interRegionalTrain": "rail" ,
    "regionalTrain": "rail" , "cityTrain": "rail" , "bus": "bus" , "privateBus": "coach" , "busRapid": "bus" ,
    "ferry": "ferry" , "subway": "subway" , "lightRail": "tram" , "monorail": "subway" , "inclined": "cable" ,
    "aerial": "cable" , "flight": "flight" , "pedestrian": "walk" , "taxi": "taxi" , "car": "car" , "bicycle": "bike" ,
}


def _place( raw: dict[ str , Any ] , fallback: Place ) -> Place:
    place = raw.get( "place" ) or {}
    location = place.get( "location" ) or {}
    if not location:
        return fallback
    return Place( name=place.get( "name" ) or fallback.name , lat=float( location[ "lat" ] ) , lon=float( location[ "lng" ] ) ,
                  stop_id=str( place.get( "id" , "" ) ) )


def _coords( text: str ) -> list[ list[ float ] ]:
    if not text:
        return []
    try:
        from app.roads.providers import polyline
        return thin( [ [ lat , lon ] for lat , lon in polyline.decode_flexible( text ) ] )
    except Exception:  # noqa: BLE001 -- a line we cannot draw is not worth losing the trip over
        return []


def plan( key: str , origin: Place , destination: Place , when: str , arrive_by: bool , timeout: float = 20.0 ) -> list[ Itinerary ]:
    if not key:
        raise SourceError( "no HERE key" )
    params: list[ tuple[ str , Any ] ] = [
        ( "origin" , f"{origin.lat:.6f},{origin.lon:.6f}" ) ,
        ( "destination" , f"{destination.lat:.6f},{destination.lon:.6f}" ) ,
        ( "return" , "polyline,travelSummary" ) ,
        ( "alternatives" , 4 ) ,
        ( "apiKey" , key ) ,
    ]
    if when:
        params.append( ( "arrivalTime" if arrive_by else "departureTime" , when ) )
    answer = get_json( URL , params , timeout=timeout )
    out = []
    for route in answer.get( "routes" , [] ) if isinstance( answer , dict ) else []:
        legs = []
        for section in route.get( "sections" , [] ):
            transport = section.get( "transport" ) or {}
            mode = MODES.get( transport.get( "mode" , "" ) , "other" )
            departure = section.get( "departure" ) or {}
            arrival = section.get( "arrival" ) or {}
            summary = section.get( "travelSummary" ) or {}
            legs.append( Leg(
                mode=mode , origin=_place( departure , origin ) , destination=_place( arrival , destination ) ,
                seconds=float( summary.get( "duration" , 0 ) ) , meters=float( summary.get( "length" , 0 ) ) ,
                start=departure.get( "time" , "" ) , end=arrival.get( "time" , "" ) ,
                line=transport.get( "shortName" ) or transport.get( "name" ) or "" ,
                operator=( section.get( "agency" ) or {} ).get( "name" , "" ) , headsign=transport.get( "headsign" , "" ) ,
                source=ID , coords=_coords( section.get( "polyline" , "" ) ) ,
                scheduled=section.get( "type" ) == "transit" ,
            ) )
        legs = [ _utc( leg ) for leg in legs if leg.seconds > 0 or leg.family != "walk" ]
        if legs:
            out.append( Itinerary( legs=legs , sources=[ ID ] ) )
    if not out and isinstance( answer , dict ) and answer.get( "notices" ):
        raise SourceError( str( answer[ "notices" ][ 0 ].get( "title" , "no route found" ) ) )
    return out


def _utc( leg: Leg ) -> Leg:
    """HERE answers in local time with an offset; the rest of the app keeps UTC."""
    from app.journey.geo import iso , parse_time
    if leg.start:
        leg.start = iso( parse_time( leg.start ) )
    if leg.end:
        leg.end = iso( parse_time( leg.end ) )
    return leg
