"""Place search by Google (Places API (New),
https://developers.google.com/maps/documentation/places/web-service), with the
same key as the Google road engine. Asked by this server, never by the
browser, so the key never reaches a screen. Three calls:

- suggest(): Autocomplete, for text still being typed. It answers names and
  place ids, not coordinates;
- details(): the point of the suggestion somebody picked;
- search(): Text Search, for finished text. Coordinates included.

Nothing is cached: Google's terms do not allow it.
"""
from __future__ import annotations

import urllib.parse
from dataclasses import dataclass
from typing import Any

from app.roads.providers.base import ProviderError , request_json

BASE = "https://places.googleapis.com/v1"
TIMEOUT = 6.0
# The widest circle Google takes for a bias, in meters.
BIAS_RADIUS = 50000.0

STATIONS = frozenset( { "train_station" , "subway_station" , "light_rail_station" , "transit_station" , "international_airport" , "airport" } )
STOPS = frozenset( { "bus_station" , "bus_stop" , "ferry_terminal" , "transit_depot" } )
ADDRESSES = frozenset( { "street_address" , "premise" , "subpremise" , "route" , "intersection" , "plus_code" } )


@dataclass( frozen=True )
class Found:
    name: str
    label: str
    kind: str = ""
    place_id: str = ""
    lat: float | None = None
    lon: float | None = None


def _kind( types: list[ str ] ) -> str:
    for kind , group in ( ( "station" , STATIONS ) , ( "stop" , STOPS ) , ( "address" , ADDRESSES ) ):
        if group.intersection( types ):
            return kind
    return "place"


def _bias( body: dict[ str , Any ] , near: tuple[ float , float ] | None ) -> dict[ str , Any ]:
    if near:
        body[ "locationBias" ] = { "circle": { "center": { "latitude": near[ 0 ] , "longitude": near[ 1 ] } , "radius": BIAS_RADIUS } }
    return body


def _text( value: Any ) -> str:
    return str( ( value or {} ).get( "text" , "" ) )


def suggest( key: str , text: str , near: tuple[ float , float ] | None = None ) -> list[ Found ]:
    answer = request_json( BASE + "/places:autocomplete" , body=_bias( { "input": text } , near ) ,
                           headers={ "X-Goog-Api-Key": key } , timeout=TIMEOUT )
    out = []
    for item in answer.get( "suggestions" , [] ):
        raw = item.get( "placePrediction" ) or {}
        label = _text( raw.get( "text" ) )
        if not raw.get( "placeId" ) or not label:
            continue
        name = _text( ( raw.get( "structuredFormat" ) or {} ).get( "mainText" ) ) or label
        out.append( Found( name=name , label=label , kind=_kind( raw.get( "types" , [] ) ) , place_id=raw[ "placeId" ] ) )
    return out


def details( key: str , place_id: str ) -> Found:
    answer = request_json( f"{BASE}/places/{urllib.parse.quote( place_id , safe='' )}" ,
                           headers={ "X-Goog-Api-Key": key , "X-Goog-FieldMask": "location,formattedAddress" } , timeout=TIMEOUT )
    spot = answer.get( "location" ) or {}
    if "latitude" not in spot or "longitude" not in spot:
        raise ProviderError( "no location for that place" )
    label = str( answer.get( "formattedAddress" , "" ) )
    return Found( name=label.split( "," )[ 0 ] , label=label , place_id=place_id , lat=float( spot[ "latitude" ] ) , lon=float( spot[ "longitude" ] ) )


def search( key: str , text: str , near: tuple[ float , float ] | None = None ) -> list[ Found ]:
    fields = ( "id" , "displayName" , "formattedAddress" , "location" , "types" )
    answer = request_json( BASE + "/places:searchText" , body=_bias( { "textQuery": text , "pageSize": 8 } , near ) ,
                           headers={ "X-Goog-Api-Key": key , "X-Goog-FieldMask": ",".join( "places." + f for f in fields ) } , timeout=TIMEOUT )
    out = []
    for raw in answer.get( "places" , [] ):
        spot = raw.get( "location" ) or {}
        if "latitude" not in spot or "longitude" not in spot:
            continue
        address = str( raw.get( "formattedAddress" , "" ) )
        name = _text( raw.get( "displayName" ) ) or address.split( "," )[ 0 ]
        label = address if not name or address.startswith( name ) else ", ".join( part for part in ( name , address ) if part )
        out.append( Found( name=name , label=label , kind=_kind( raw.get( "types" , [] ) ) , place_id=raw.get( "id" , "" ) ,
                           lat=float( spot[ "latitude" ] ) , lon=float( spot[ "longitude" ] ) ) )
    return out
