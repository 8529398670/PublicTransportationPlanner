"""Finding places: search by Google, or by OpenStreetMap (Nominatim for
addresses, Transitous for stops and stations), as each person chose
(app/models/place_search.py); and turning what someone typed or pasted
-- "lat, lon", a Google or Apple Maps link, an address -- into one point."""
from __future__ import annotations

import re
from typing import Annotated , ClassVar , Literal

from msgspec import Meta
from starlette.requests import Request

from app.apidocs import QUERY , NoInput , Reply , route
from app.apidocs import Request as RequestType
from app.journey import transitous
from app.journey.geo import SourceError
from app.models import place_search
from app.core.security import actor_from
from app.places import geocode , google , maplinks
from app.roads.access import access_for , get_config , get_store
from app.roads.providers import ProviderError
from app.routes.helpers import Refused

_COORDS = re.compile( r"^\s*(-?\d{1,2}(?:\.\d+)?)\s*[, ]\s*(-?\d{1,3}(?:\.\d+)?)\s*$" )

# A whole-word number, with a letter at most: 350, 12b; not 5th.
_NUMBER = re.compile( r"\b\d+[a-zA-Z]?\b" )

PlaceSource = Literal[ "google" , "osm" ]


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


class SuggestedPlace( Reply ):
    """A suggestion for text still being typed."""

    api_name: ClassVar[ str ] = "SuggestedPlace"
    name: str
    label: str
    lat: Annotated[ float | None , Meta( description="Null for Google's: send place_id to POST /api/places/resolve." ) ]
    lon: float | None
    kind: str = ""
    place_id: str = ""


class SuggestReply( Reply ):
    source: Annotated[ str , Meta( description="Who answered: google, or osm (OpenStreetMap and Transitous)." ) ]
    places: list[ SuggestedPlace ]


Near = tuple[ float , float ] | None


def _near( body: SearchQuery ) -> Near:
    return ( body.near_lat , body.near_lon ) if body.near_lat is not None and body.near_lon is not None else None


def _google_key( request: Request ) -> str:
    """The key to ask Google with, or "" when this person's searches go to
    OpenStreetMap: their choice, or no Google key they may use."""
    actor = actor_from( request )
    if actor is None or place_search.get_source( get_store( request ) , actor.user.id ) != place_search.GOOGLE:
        return ""
    return access_for( request ).keys.get( "google" , "" )


def _house_number( text: str ) -> str:
    """The number in "350 5th Ave" or "Hauptstr. 5"; "" when there is none."""
    found = _NUMBER.search( text )
    return found.group( 0 ).lower() if found and len( text.split() ) > 1 else ""


def _transitous( request: Request , text: str , near: Near ) -> list[ FoundPlace ]:
    """Stops, stations and places by Transitous. It always answers with
    something, however far from what was asked, so when text has a house number
    only the places with that number are kept."""
    base_url = get_config( request ).file.journey.transitous_url
    if not base_url:
        return []
    number = _house_number( text )
    out: list[ FoundPlace ] = []
    try:
        for item in transitous.geocode( base_url , text , near ):
            areas = [ a.get( "name" , "" ) for a in item.get( "areas" , [] ) if a.get( "matched" ) or a.get( "default" ) ]
            label = ", " . join( [ item.get( "name" , "" ) ] + [ a for a in reversed( areas ) if a and a != item.get( "name" ) ][ :2 ] )
            if number and number not in re.findall( r"\w+" , label.lower() ):
                continue
            out.append( FoundPlace( name=item.get( "name" , "" ) , label=label , lat=float( item[ "lat" ] ) , lon=float( item[ "lon" ] ) ,
                                    kind=str( item.get( "type" , "" ) ).lower() ) )
    except ( SourceError , KeyError , ValueError ):
        return []
    return _unique( out )


def _nominatim( request: Request , text: str , near: Near ) -> list[ FoundPlace ]:
    base_url = get_config( request ).file.places.geocoder_url
    if not base_url:
        return []
    bbox = [ near[ 0 ] - 0.5 , near[ 1 ] - 0.5 , near[ 0 ] + 0.5 , near[ 1 ] + 0.5 ] if near else []
    try:
        found = geocode.search( base_url , text , bbox )
    except geocode.GeocodeError:
        return []
    out = []
    for place in found:
        parts = [ part.strip() for part in place.name.split( "," ) ]
        # "350, 5th Avenue, ..." is named by its number and street.
        name = " ".join( parts[ :2 ] ) if _NUMBER.fullmatch( parts[ 0 ] ) else parts[ 0 ]
        out.append( FoundPlace( name=name , label=place.name , lat=place.lat , lon=place.lon , kind="address" ) )
    return out


def _unique( places: list[ FoundPlace ] ) -> list[ FoundPlace ]:
    """Transitous answers one row per platform or feed, so a big station can
    come back several times under the same label: keep the first of each."""
    seen: set[ str ] = set()
    unique: list[ FoundPlace ] = []
    for place in places:
        key = place.label.strip().lower()
        if key in seen:
            continue
        seen.add( key )
        unique.append( place )
    return unique[ :8 ]


def _search( request: Request , text: str , near: Near ) -> list[ FoundPlace ]:
    """Finished text -> places, the best first. Google where this person uses
    it; OpenStreetMap otherwise, and when Google fails or finds nothing. There
    an address is Nominatim's to answer, and a name Transitous' (which knows
    stations), each with the other behind it."""
    key = _google_key( request )
    if key:
        try:
            found = google.search( key , text , near )
        except ProviderError:
            found = []
        if found:
            return _unique( [ FoundPlace( name=p.name , label=p.label , lat=p.lat or 0.0 , lon=p.lon or 0.0 , kind=p.kind ) for p in found ] )
    if _house_number( text ):
        return _unique( _nominatim( request , text , near ) + _transitous( request , text , near ) )
    return _transitous( request , text , near ) or _unique( _nominatim( request , text , near ) )


@route(
    "GET /api/places/search" , summary="Search places" , tag="Places" ,
    description="Places, stops and stations matching a name, nearest to near_lat/near_lon first when given." ,
    mcp="search_places" , read_only=True , errors=( 400 , ) ,
)
def search_places( request: Request , body: SearchQuery ) -> SearchReply:
    if not body.q.strip():
        raise Refused( 400 , "q must be 1-200 characters" )
    return SearchReply( places=_search( request , body.q , _near( body ) ) )


@route(
    "GET /api/places/suggest" , summary="Suggest places while typing" , tag="Places" ,
    description="Places for text that is not finished yet, by Google or OpenStreetMap, whichever you chose "
    "(POST /api/account/place-search). Google's come without coordinates. With source osm, addresses are only looked "
    "up by GET /api/places/search: the public Nominatim does not allow searching on every key." ,
    mcp_http="for a search box; search_places answers finished text, with coordinates" , errors=( 400 , ) ,
)
def suggest_places( request: Request , body: SearchQuery ) -> SuggestReply:
    text = body.q.strip()
    if not text:
        raise Refused( 400 , "q must be 1-200 characters" )
    key = _google_key( request )
    if key:
        try:
            return SuggestReply( source=place_search.GOOGLE , places=[
                SuggestedPlace( name=p.name , label=p.label , lat=None , lon=None , kind=p.kind , place_id=p.place_id )
                for p in google.suggest( key , text , _near( body ) ) ] )
        except ProviderError:
            pass
    return SuggestReply( source=place_search.OSM , places=[
        SuggestedPlace( name=p.name , label=p.label , lat=p.lat , lon=p.lon , kind=p.kind ) for p in _transitous( request , text , _near( body ) ) ] )


class PlaceSearchReply( Reply ):
    source: Annotated[ PlaceSource , Meta( description="What you chose: google unless you changed it." ) ]
    using: Annotated[ PlaceSource , Meta( description="What your searches ask now: osm while there is no Google key you may use." ) ]


def _place_search( request: Request ) -> PlaceSearchReply:
    chosen = place_search.get_source( get_store( request ) , actor_from( request ).user.id )
    return PlaceSearchReply( source=chosen , using="google" if _google_key( request ) else "osm" )  # type: ignore[arg-type]


@route(
    "GET /api/account/place-search" , summary="Your place search service" , tag="Account" ,
    description="Whether your place searches ask Google or OpenStreetMap." ,
    mcp="get_place_search" , read_only=True ,
)
def get_place_search( request: Request , body: NoInput ) -> PlaceSearchReply:
    return _place_search( request )


class SetPlaceSearch( RequestType ):
    source: Annotated[ PlaceSource , Meta( description="google needs a Google key, yours or the owner's shared one; osm needs none." ) ]


@route(
    "POST /api/account/place-search" , summary="Choose your place search service" , tag="Account" ,
    description="Sends your place searches to Google or to OpenStreetMap." ,
    mcp="set_place_search" ,
)
def set_place_search( request: Request , body: SetPlaceSearch ) -> PlaceSearchReply:
    if not place_search.set_source( get_store( request ) , actor_from( request ).user.id , body.source ):
        raise Refused.internal( "place search: the signed-in account has no record" )
    return _place_search( request )


class ResolveRequest( RequestType ):
    text: Annotated[ str , Meta( min_length=1 , max_length=2000 , extra={ "error": "text must be 1-2000 characters" } ) ]
    place_id: Annotated[ str , Meta( pattern=r"^[A-Za-z0-9_-]{0,400}$" , description="The place_id of a suggestion from GET /api/places/suggest; text is looked up if it cannot be read." ,
                                     extra={ "error": "unknown place_id" } ) ] = ""


@route(
    "POST /api/places/resolve" , summary="Resolve a place" , tag="Places" ,
    description="One point from what someone typed or pasted: \"lat, lon\", a Google or Apple Maps link (short links "
    "too), or a name or address (the best match)." ,
    mcp="resolve_place" , read_only=True , errors=( 404 , ) ,
)
def resolve_place( request: Request , body: ResolveRequest ) -> FoundPlace:
    text = body.text.strip()
    key = _google_key( request ) if body.place_id else ""
    if key:
        try:
            spot = google.details( key , body.place_id )
            return FoundPlace( name=spot.name or text , label=spot.label or text , lat=spot.lat or 0.0 , lon=spot.lon or 0.0 , kind="address" )
        except ProviderError:
            pass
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
    key = _google_key( request )
    if key:
        # Google's first suggestion reads a short address better than its text
        # search, which drops what does not fit places near this server.
        try:
            first = next( iter( google.suggest( key , text ) ) , None )
            if first is not None:
                spot = google.details( key , first.place_id )
                return FoundPlace( name=first.name , label=first.label , lat=spot.lat or 0.0 , lon=spot.lon or 0.0 , kind=first.kind )
        except ProviderError:
            pass
    places = _search( request , text , None )
    if not places:
        raise Refused( 404 , "no place found for that" )
    return places[ 0 ]
