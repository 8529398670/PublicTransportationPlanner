"""Builds the composer's Sources for one request: the configured addresses
(config.yaml journey:), the road engines and keys this person may use
(app/roads/access.py), and their fare overrides (app/models/fares.py).
"""
from __future__ import annotations

import functools

from starlette.requests import Request

from app.journey import flights , google_transit , here_transit , transitous
from app.journey.compose import Sources
from app.journey.model import Place
from app.journey.road import RoadContext
from app.roads import access as roads

# Free engines are asked first for every road leg; keyed ones (which spend a
# quota) only when no free one answers.
FREE_ROAD = [ "osrm" , "valhalla" ]


@functools.lru_cache( maxsize=4096 )
def _country( url: str , lat: float , lon: float ) -> str:
    found = transitous.country_at( url , lat , lon ) if url else ""
    return found or flights.country_near( ( lat , lon ) )


def sources_for( request: Request ) -> Sources:
    cfg = roads.get_config( request ).file.journey
    access = roads.access_for( request )
    transitous_url = cfg.transitous_url
    timeout = float( cfg.timeout_s )

    def drive( origin: Place , destination: Place ):
        points = [ origin.point() , destination.point() ]
        found = roads.drive( access , points , FREE_ROAD )
        if found is None and cfg.keyed_road_fallback:
            found = roads.drive( access , points , [ e for e in access.usable_ids( None ) if e not in FREE_ROAD ] )
        if found is None:
            return None
        engine_id , candidate = found
        coords = [ [ round( lat , 6 ) , round( lon , 6 ) ] for lat , lon in candidate.coords ]
        if len( coords ) > 400:
            step = len( coords ) / 400
            coords = [ coords[ int( i * step ) ] for i in range( 400 ) ] + [ coords[ -1 ] ]
        return candidate.seconds , candidate.meters , coords , engine_id

    def country( lat: float , lon: float ) -> str:
        return _country( transitous_url , round( lat , 2 ) , round( lon , 2 ) )

    overrides: dict = {}
    try:
        from app.models import fares as fare_model
        overrides = fare_model.overrides_for( request )
    except ImportError:
        overrides = {}

    others = {}
    if cfg.here_transit and access.keys.get( "here" ):
        key = access.keys[ "here" ]
        others[ here_transit.ID ] = lambda o , d , when , arrive , modes: here_transit.plan( key , o , d , when , arrive , timeout )
    if cfg.google_transit and access.keys.get( "google" ):
        key = access.keys[ "google" ]
        others[ google_transit.ID ] = lambda o , d , when , arrive , modes: google_transit.plan( key , o , d , when , arrive , timeout )
    return Sources(
        transitous_url=transitous_url , others=others ,
        road=RoadContext( drive=drive , country=country , overrides=overrides ) ,
        flights=bool( cfg.flights ) , timeout=timeout ,
    )
