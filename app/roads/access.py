"""What the rest of the app calls to use the road engines (app/roads/providers).

Two parts:
- access_for( request ): which engines this person may ask, with the keys they
  would be asked with (their own, or the owner's shared ones where the owner's
  policy lets them: app/models/provider_keys.py), the engine addresses from
  config.yaml's providers section, and the timeout;
- drive( access , points ): a plain fastest car route from the usable engines,
  asked in parallel, the free ones (OSRM, Valhalla) first. This is what a taxi,
  rideshare, rental car or tuk-tuk leg of a trip needs: drive time, distance
  and the line to draw.

A key is never returned to a screen; it only travels to the engine it belongs to.
"""
from __future__ import annotations

import concurrent.futures
import time
from dataclasses import dataclass , field

from starlette.requests import Request

from app.core.db import Store
from app.core.config import Config
from app.core.security import actor_from , bound_store , manager_from
from app.models import provider_keys
from app.models.users import get_owner_id
from app.roads.providers import ENGINES , Candidate , ProviderError
from app.roads.providers.base import Ask , Points , cached_fetch

# A leg's route is wanted quickly: an engine slower than this is left out,
# whatever providers.timeout_s allows the Settings screen's Test button.
DRIVE_TIMEOUT_S = 8.0

_pool = concurrent.futures.ThreadPoolExecutor( max_workers=8 , thread_name_prefix="road-engine" )


@dataclass( frozen=True )
class Access:
    """Where each engine is and the key this person asks it with: what makes it
    usable. own_required are the engines whose shared key this person may not
    use (the owner's policy), for why_not."""

    keys: dict[ str , str ] = field( repr=False )
    urls: dict[ str , str ]
    timeout: float
    own_required: frozenset[ str ] = frozenset()

    def usable( self , engine_id: str ) -> bool:
        engine = ENGINES[ engine_id ]
        if engine.url_key and not self.urls.get( engine_id ):
            return False
        if engine.needs_key and not self.keys.get( engine_id ):
            # GraphHopper self-hosted needs no key; the hosted one does.
            return engine_id == "graphhopper" and "graphhopper.com" not in self.urls.get( engine_id , "" )
        return True

    def why_not( self , engine_id: str ) -> str:
        engine = ENGINES[ engine_id ]
        if engine.url_key and not self.urls.get( engine_id ):
            return f"switched off (providers.{engine.url_key} is empty)"
        if engine_id in self.own_required:
            return "needs your own API key: add it on the Settings screen"
        return "no API key yet: add your own on the Settings screen, or ask the owner for a shared one"

    def usable_ids( self , engine_ids: list[ str ] | None = None ) -> list[ str ]:
        """The usable road engines among engine_ids (default: all; data sources
        are never routing engines), free ones first,
        each group in the order ENGINES lists them."""
        wanted = [ engine_id for engine_id in ( ENGINES if engine_ids is None else engine_ids ) if engine_id in ENGINES and ENGINES[ engine_id ].kind == "road" ]
        ready = [ engine_id for engine_id in wanted if self.usable( engine_id ) ]
        return sorted( ready , key=lambda engine_id: ENGINES[ engine_id ].needs_key )


def get_config( request: Request ) -> Config:
    """The running configuration, read once per request (app/routes/helpers.py
    has the same; this module may not import that package, which imports it)."""
    return request.app.state.settings.get()


def get_store( request: Request ) -> Store:
    """The database this request is bound to: its own instance's, or control.db
    for the owner's own screens. Never another."""
    store = bound_store( request )
    if store is None:
        raise RuntimeError( "this request is bound to no database" )
    return store


def engine_urls( request: Request ) -> dict[ str , str ]:
    providers = get_config( request ).file.providers
    return { engine_id: getattr( providers , engine.url_key ) for engine_id , engine in ENGINES.items() if engine.url_key }


def is_owner( request: Request ) -> bool:
    """The owner: in control, or as the seat in an instance (the seat is each
    instance's owner), by session or key."""
    actor = actor_from( request )
    return actor is not None and actor.user.id == get_owner_id( get_store( request ) )


def control_store( request: Request ) -> Store:
    """control.db, where the whole server's routing engine key policy and any
    shared key config.yaml could not take are kept (app/models/provider_keys.py).
    Nothing of an instance is ever read from it."""
    return manager_from( request ).control


def access_for( request: Request ) -> Access:
    """The engines as the signed-in person may use them: their own keys, and
    the owner's shared ones where the policy lets them (provider_keys.effective)."""
    cfg = get_config( request )
    store = get_store( request )
    actor = actor_from( request )
    owner = is_owner( request )
    control = control_store( request )
    shared = provider_keys.get_all( control , cfg.file , store )
    own = provider_keys.get_user_keys( store , actor.user.id ) if actor is not None else {}
    policy = provider_keys.get_policy( control )
    keys , _ = provider_keys.effective( shared , own , policy , owner )
    own_required = frozenset() if owner else frozenset( engine_id for engine_id , mode in policy.items() if mode == provider_keys.OWN )
    return Access( keys=keys , urls=engine_urls( request ) , timeout=float( cfg.file.providers.timeout_s ) , own_required=own_required )


def drive( access: Access , points: Points , engine_ids: list[ str ] | None = None ) -> tuple[ str , Candidate ] | None:
    """A plain fastest car route through points ([ ( lat , lon ) , ... ], at
    least two) as ( engine id , its best candidate ), or None when no usable
    engine answered. Every usable engine among engine_ids (default: all) is
    asked at once, free ones first; the first of them in that order to answer
    is returned, so one slow engine delays the answer only while a more
    preferred one has not yet answered or failed. Answers are cached by
    engine, points and key (base.cached_fetch), so asking again is free."""
    if len( points ) < 2:
        return None
    ids = access.usable_ids( engine_ids )
    if not ids:
        return None
    timeout = min( access.timeout , DRIVE_TIMEOUT_S )
    ask = Ask()
    futures = {
        engine_id: _pool.submit( cached_fetch , ENGINES[ engine_id ] , points , ask , access.keys.get( engine_id , "" ) , access.urls.get( engine_id , "" ) , timeout )
        for engine_id in ids
    }
    deadline = time.monotonic() + timeout + 1.0
    found: tuple[ str , Candidate ] | None = None
    for engine_id in ids:
        try:
            candidates = futures[ engine_id ].result( timeout=max( 0.0 , deadline - time.monotonic() ) )
        except ( ProviderError , concurrent.futures.TimeoutError ):
            continue
        except Exception:  # noqa: BLE001 -- one engine's surprise must not lose the others' answers
            continue
        if candidates:
            found = ( engine_id , candidates[ 0 ] )
            break
    for future in futures.values():
        future.cancel()
    return found
