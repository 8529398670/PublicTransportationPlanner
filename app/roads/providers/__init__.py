"""The road engines: routing services asked for a drive time, a distance and a
line to draw, for the legs of a trip that go by road (taxi, rideshare, rental
car, tuk-tuk). app/roads/access.py asks them.

One module per engine. Each has an ENGINE (base.Engine) saying what it is
called, whether it needs an API key, where to get one, and a fetch() that
turns waypoints into candidate lines. ENGINES lists them in the order the
screens show them.

Keys are entered on the Settings screen: each person's own are sealed on
their account, and the owner's shared ones are written to config.yaml's
provider_keys section (app/models/provider_keys.py). Engines' addresses are in
config.yaml's providers section; an empty address switches that engine off.
"""
from __future__ import annotations

from app.roads.providers import data , google , graphhopper , here , mapbox , ors , osrm , tomtom , valhalla
from app.roads.providers.base import Candidate , Engine , ProviderError

ENGINES: dict[ str , Engine ] = {
    engine.id: engine
    for engine in (
        valhalla.ENGINE ,
        osrm.ENGINE ,
        ors.ENGINE ,
        graphhopper.ENGINE ,
        tomtom.ENGINE ,
        here.ENGINE ,
        mapbox.ENGINE ,
        google.ENGINE ,
        *data.ENGINES ,
    )
}

__all__ = [ "ENGINES" , "Candidate" , "Engine" , "ProviderError" ]
