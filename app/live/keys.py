"""The data-source keys a person may use (AeroDataBox, Aviationstack,
Travelpayouts, SerpApi, Parse.bot): their own, or the owner's shared ones where
the owner's policy lets them. Same system as the road engines' keys
(app/roads/access.py), restricted to the data engines."""
from __future__ import annotations

from app.roads.access import access_for
from app.roads.providers import ENGINES


def data_ids() -> list[ str ]:
    return [ engine_id for engine_id , engine in ENGINES.items() if engine.kind == "data" ]


def data_keys( request ) -> dict[ str , str ]:
    """Data source id -> key, for each one this person has a key for."""
    keys = access_for( request ).keys
    return { engine_id: keys[ engine_id ] for engine_id in data_ids() if keys.get( engine_id ) }
