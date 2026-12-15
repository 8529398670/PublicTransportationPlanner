"""Which service one person's place searches ask: Google (the default, used
while they have a Google key, their own or the owner's shared one) or
OpenStreetMap. Kept on the account, so it follows them to every browser."""
from __future__ import annotations

from app.core.db import BUCKET_USERS , Record , Store

FIELD = "place_search"
GOOGLE = "google"
OSM = "osm"
SOURCES = ( GOOGLE , OSM )


def get_source( store: Store , user_id: int ) -> str:
    chosen = ( store.get( BUCKET_USERS , user_id ) or {} ).get( FIELD )
    return chosen if chosen in SOURCES else GOOGLE


def set_source( store: Store , user_id: int , source: str ) -> bool:
    """False if there is no such account."""
    if source not in SOURCES:
        raise ValueError( f"unknown place search source {source!r}" )

    def mutate( record: Record ) -> None:
        record[ FIELD ] = source

    return store.update_value( BUCKET_USERS , user_id , mutate ) is not None
