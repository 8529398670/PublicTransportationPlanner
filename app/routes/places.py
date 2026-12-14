"""Finding places: search by name (Transitous' worldwide search, which knows
stops and stations, then Nominatim), and turning what someone typed or pasted
-- "lat, lon", a Google or Apple Maps link, an address -- into one point."""
from __future__ import annotations

import re
from typing import Annotated , ClassVar

from msgspec import Meta
from starlette.requests import Request

from app.apidocs import QUERY , Reply , route
from app.apidocs import Request as RequestType
from app.journey import transitous
from app.journey.geo import SourceError
from app.places import geocode , maplinks
from app.roads.access import get_config
from app.routes.helpers import Refused

_COORDS = re.compile( r"^\s*(-?\d{1,2}(?:\.\d+)?)\s*[, ]\s*(-?\d{1,3}(?:\.\d+)?)\s*$" )


class FoundPlace( Reply ):
    """A place a search found."""

    api_name: ClassVar[ str ] = "FoundPlace"
    name: str
    label: str
    lat: float
    lon: float
    kind: str = ""


class SearchQuery( RequestType ):
    q: Annotated[ str , QUERY , Meta( max_length=200 , extra={ "error": "q must be 1-200 characters" } ) ] = ""
    near_lat: Annotated[ float , QUERY , Meta( ge=-90 , le=90 ) ] | None = None
    near_lon: Annotated[ float , QUERY , Meta( ge=-180 , le=180 ) ] | None = None


class SearchReply( Reply ):
    places: list[ FoundPlace ]


def _search( request: Request , text: str , near: tuple[ float , float ] | None ) -> list[ FoundPlace ]:
    cfg = get_config( request ).file
    out: list[ FoundPlace ] = []
    if cfg.journey.transitous_url:
        try:
            for item in transitous.geocode( cfg.journey.transitous_url , text , near ):
                areas = [ a.get( "name" , "" ) for a in item.get( "areas" , [] ) if a.get( "matched" ) or a.get( "default" ) ]
                label = ", " . join( [ item.get( "name" , "" ) ] + [ a for a in reversed( areas ) if a and a != item.get( "name" ) ][ :2 ] )
                out.append( FoundPlace( name=item.get( "name" , "" ) , label=label , lat=float( item[ "lat" ] ) , lon=float( item[ "lon" ] ) ,
                                        kind=str( item.get( "type" , "" ) ).lower() ) )
        except ( SourceError , KeyError , ValueError ):
            out = []
    if not out and cfg.places.geocoder_url:
        try:
            for place in geocode.search( cfg.places.geocoder_url , text , [] ):
                out.append( FoundPlace( name=place.name.split( "," )[ 0 ] , label=place.name , lat=place.lat , lon=place.lon , kind="address" ) )
        except geocode.GeocodeError:
            pass
    # Transitous answers one row per platform or feed, so a big station can
    # come back several times under the same label: keep the first of each.
    seen: set[ str ] = set()
    unique: list[ FoundPlace ] = []
    for place in out:
        key = place.label.strip().lower()
        if key in seen:
            continue
        seen.add( key )
        unique.append( place )
    return unique[ :8 ]


@route(
    "GET /api/places/search" , summary="Search places" , tag="Places" ,
    description="Places, stops and stations matching a name, nearest to near_lat/near_lon first when given." ,
    mcp="search_places" , read_only=True , errors=( 400 , ) ,
)
def search_places( request: Request , body: SearchQuery ) -> SearchReply:
    if not body.q.strip():
        raise Refused( 400 , "q must be 1-200 characters" )
    near = ( body.near_lat , body.near_lon ) if body.near_lat is not None and body.near_lon is not None else None
    return SearchReply( places=_search( request , body.q , near ) )


class ResolveRequest( RequestType ):
    text: Annotated[ str , Meta( min_length=1 , max_length=2000 , extra={ "error": "text must be 1-2000 characters" } ) ]


@route(
    "POST /api/places/resolve" , summary="Resolve a place" , tag="Places" ,
    description="One point from what someone typed or pasted: \"lat, lon\", a Google or Apple Maps link (short links "
    "too), or a name or address (the best match)." ,
    mcp="resolve_place" , read_only=True , errors=( 404 , ) ,
)
def resolve_place( request: Request , body: ResolveRequest ) -> FoundPlace:
    text = body.text.strip()
    found = _COORDS.match( text )
    if found:
        lat , lon = float( found.group( 1 ) ) , float( found.group( 2 ) )
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return FoundPlace( name=f"{lat:.5f}, {lon:.5f}" , label=f"{lat:.5f}, {lon:.5f}" , lat=lat , lon=lon , kind="point" )
    try:
        link = maplinks.resolve( text )
    except maplinks.MapLinkError as error:
        raise Refused( 404 , f"could not read that map link: {error}" ) from None
    if isinstance( link , maplinks.Point ):
        name = link.label or f"{link.lat:.5f}, {link.lon:.5f}"
        return FoundPlace( name=name , label=name , lat=link.lat , lon=link.lon , kind="point" )
    if isinstance( link , maplinks.Query ):
        text = link.text
    places = _search( request , text , None )
    if not places:
        raise Refused( 404 , "no place found for that" )
    return places[ 0 ]
