"""Google Routes API, transit mode
(https://developers.google.com/maps/documentation/routes/transit-route):
one more opinion, with fares where Google knows them. Uses the Google key
from the road engines' keys (a billed Cloud project with the Routes API on).
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.journey.geo import SourceError , decode_polyline , get_json , thin
from app.journey.model import Cost , Itinerary , Leg , Place

ID = "google_transit"
NAME = "Google Transit"
URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
FIELDS = ",".join( (
    "routes.legs.steps.travelMode" , "routes.legs.steps.staticDuration" , "routes.legs.steps.distanceMeters" ,
    "routes.legs.steps.polyline.encodedPolyline" , "routes.legs.steps.startLocation" , "routes.legs.steps.endLocation" ,
    "routes.legs.steps.transitDetails" , "routes.travelAdvisory.transitFare" ,
) )

VEHICLES: dict[ str , str ] = {
    "BUS": "bus" , "INTERCITY_BUS": "coach" , "TROLLEYBUS": "bus" , "RAIL": "rail" , "HEAVY_RAIL": "rail" ,
    "COMMUTER_TRAIN": "rail" , "HIGH_SPEED_TRAIN": "high_speed_rail" , "LONG_DISTANCE_TRAIN": "long_distance_rail" ,
    "SUBWAY": "subway" , "METRO_RAIL": "subway" , "MONORAIL": "subway" , "TRAM": "tram" , "FERRY": "ferry" ,
    "CABLE_CAR": "cable" , "FUNICULAR": "cable" , "GONDOLA_LIFT": "cable" , "SHARE_TAXI": "shared_taxi" , "OTHER": "other" ,
}


def _seconds( text: str ) -> float:
    return float( text.rstrip( "s" ) or 0 ) if text else 0.0


def _latlng( raw: dict[ str , Any ] , fallback: Place , name: str = "" ) -> Place:
    point = ( raw or {} ).get( "latLng" ) or {}
    if not point:
        return fallback
    return Place( name=name or fallback.name , lat=float( point[ "latitude" ] ) , lon=float( point[ "longitude" ] ) )


def plan( key: str , origin: Place , destination: Place , when: str , arrive_by: bool , timeout: float = 20.0 ) -> list[ Itinerary ]:
    if not key:
        raise SourceError( "no Google key" )
    body: dict[ str , Any ] = {
        "origin": { "location": { "latLng": { "latitude": origin.lat , "longitude": origin.lon } } } ,
        "destination": { "location": { "latLng": { "latitude": destination.lat , "longitude": destination.lon } } } ,
        "travelMode": "TRANSIT" ,
        "computeAlternativeRoutes": True ,
    }
    if when:
        body[ "arrivalTime" if arrive_by else "departureTime" ] = when
    answer = get_json( URL , headers={ "X-Goog-Api-Key": key , "X-Goog-FieldMask": FIELDS } , body=body , timeout=timeout )
    out = []
    for route in answer.get( "routes" , [] ) if isinstance( answer , dict ) else []:
        legs: list[ Leg ] = []
        for part in route.get( "legs" , [] ):
            for step in part.get( "steps" , [] ):
                transit = step.get( "transitDetails" )
                coords = thin( decode_polyline( ( step.get( "polyline" ) or {} ).get( "encodedPolyline" , "" ) ) )
                seconds = _seconds( step.get( "staticDuration" , "" ) )
                meters = float( step.get( "distanceMeters" ) or 0 )
                if transit:
                    stops = transit.get( "stopDetails" ) or {}
                    line = transit.get( "transitLine" ) or {}
                    vehicle = ( line.get( "vehicle" ) or {} ).get( "type" , "OTHER" )
                    agencies = line.get( "agencies" ) or [ {} ]
                    start = stops.get( "departureTime" , "" )
                    end = stops.get( "arrivalTime" , "" )
                    legs.append( Leg(
                        mode=VEHICLES.get( vehicle , "other" ) ,
                        origin=_latlng( ( stops.get( "departureStop" ) or {} ).get( "location" , {} ) , origin ,
                                        ( stops.get( "departureStop" ) or {} ).get( "name" , "" ) ) ,
                        destination=_latlng( ( stops.get( "arrivalStop" ) or {} ).get( "location" , {} ) , destination ,
                                             ( stops.get( "arrivalStop" ) or {} ).get( "name" , "" ) ) ,
                        seconds=seconds , meters=meters , start=start , end=end ,
                        line=line.get( "nameShort" ) or line.get( "name" ) or "" , operator=agencies[ 0 ].get( "name" , "" ) ,
                        headsign=transit.get( "headsign" , "" ) , source=ID , coords=coords , scheduled=bool( start ) ,
                    ) )
                    continue
                walk_origin = _latlng( step.get( "startLocation" , {} ) , origin )
                walk_destination = _latlng( step.get( "endLocation" , {} ) , destination )
                if legs and legs[ -1 ].mode == "walk" and not legs[ -1 ].scheduled:
                    legs[ -1 ].seconds += seconds
                    legs[ -1 ].meters += meters
                    legs[ -1 ].destination = walk_destination
                    legs[ -1 ].coords += coords
                else:
                    legs.append( Leg( mode="walk" , origin=walk_origin , destination=walk_destination , seconds=seconds , meters=meters ,
                                      source=ID , coords=coords ) )
        _name_walk_ends( legs , origin , destination )
        fare = ( route.get( "travelAdvisory" ) or {} ).get( "transitFare" )
        if fare and legs:
            amount = float( fare.get( "units" , 0 ) or 0 ) + float( fare.get( "nanos" , 0 ) or 0 ) / 1e9
            first_transit = next( ( leg for leg in legs if leg.scheduled ) , None )
            if first_transit:
                first_transit.cost = Cost( amount=round( amount , 2 ) , currency=fare.get( "currencyCode" , "USD" ) , estimate=False )
        if legs:
            out.append( Itinerary( legs=legs , sources=[ ID ] ) )
    return out


def _name_walk_ends( legs: list[ Leg ] , origin: Place , destination: Place ) -> None:
    """Walks take their names from the stops they join."""
    for index , leg in enumerate( legs ):
        if leg.mode != "walk":
            continue
        leg.origin = replace( leg.origin , name=legs[ index - 1 ].destination.name if index > 0 else origin.name )
        leg.destination = replace( leg.destination , name=legs[ index + 1 ].origin.name if index + 1 < len( legs ) else destination.name )
