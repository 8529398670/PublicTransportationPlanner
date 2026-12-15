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


def country_at( request: Request , lat: float , lon: float ) -> str:
    """The ISO country code at a point ("" when it cannot be told)."""
    cfg = roads.get_config( request ).file.journey
    return _country( cfg.transitous_url , round( lat , 2 ) , round( lon , 2 ) )


def sources_for( request: Request ) -> Sources:
    overrides: dict = {}
    try:
        from app.models import fares as fare_model
        overrides = fare_model.overrides_for( request )
    except ImportError:
        overrides = {}
    return sources_from( roads.get_config( request ).file.journey , roads.access_for( request ) , overrides )


def sources_from( cfg , access: roads.Access , overrides: dict ) -> Sources:
    """The composer's Sources from the journey config, the engines a person
    may use and their fare overrides: what sources_for builds for a request,
    and what a job (no request) builds for a person."""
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
        flights=bool( cfg.flights ) , coach_fares=bool( cfg.coach_fares ) , timeout=timeout , data_keys=_data_keys( access ) ,
    )


def _data_keys( access: roads.Access ) -> dict[ str , str ]:
    """The schedule and price sources (app/live) this person has a key for."""
    from app.live.keys import data_ids
    return { engine_id: access.keys[ engine_id ] for engine_id in data_ids() if access.keys.get( engine_id ) }
