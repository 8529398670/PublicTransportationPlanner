"""Watches: a person asks for one of their saved trips to be checked now and
then (app/routes/watches.py runs the check), and what it finds is kept as
observations (app/models/observations.py).

One watch per saved trip. Switching it off keeps the record (and its last
run); the watch goes with its trip.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime , timedelta

from app.core import encryption
from app.core.db import BUCKET_TRIPS , BUCKET_WATCHES , Record , Store
from app.models import from_iso , to_iso , utc_now
from app.models import users
from app.models.user_data import register_user_data_not_copied

EVERY_HOURS_DEFAULT = 24
EVERY_HOURS_MIN = 6
EVERY_HOURS_MAX = 24 * 30
ERROR_MAX = 500
# Watches one person may have switched on.
WATCHES_MAX = 50


class BadWatchError( ValueError ):
    pass


class WatchLimitError( Exception ):
    def __init__( self ) -> None:
        super().__init__( f"you can watch at most {WATCHES_MAX} trips; switch some off first" )


@dataclass
class Watch:
    id: str
    user_id: int
    trip_id: str
    enabled: bool
    every_hours: int
    last_run: datetime | None
    last_error: str
    next_run: datetime | None
    created_at: datetime
    updated_at: datetime

    def to_record( self ) -> Record:
        return {
            "id": self.id ,
            "name": self.trip_id ,
            "user_id": self.user_id ,
            "trip_id": self.trip_id ,
            "enabled": self.enabled ,
            "every_hours": self.every_hours ,
            "last_run": to_iso( self.last_run ) ,
            "last_error": self.last_error ,
            "next_run": to_iso( self.next_run ) ,
            "created_at": to_iso( self.created_at ) ,
            "updated_at": to_iso( self.updated_at ) ,
        }

    @classmethod
    def from_record( cls , record: Record ) -> "Watch":
        return cls(
            id=record[ "id" ] , user_id=record[ "user_id" ] , trip_id=record[ "trip_id" ] , enabled=bool( record[ "enabled" ] ) ,
            every_hours=int( record[ "every_hours" ] ) , last_run=from_iso( record.get( "last_run" ) ) ,
            last_error=record.get( "last_error" , "" ) , next_run=from_iso( record.get( "next_run" ) ) ,
            created_at=from_iso( record[ "created_at" ] ) , updated_at=from_iso( record[ "updated_at" ] ) ,
        )


def clean_every( hours: int | None ) -> int:
    if hours is None:
        return EVERY_HOURS_DEFAULT
    if not EVERY_HOURS_MIN <= int( hours ) <= EVERY_HOURS_MAX:
        raise BadWatchError( f"every_hours must be {EVERY_HOURS_MIN}-{EVERY_HOURS_MAX}" )
    return int( hours )


def get_watch( store: Store , watch_id: str ) -> Watch | None:
    record = store.get( BUCKET_WATCHES , watch_id )
    return None if record is None else Watch.from_record( record )


def list_watches( store: Store , user_id: int | None = None ) -> list[ Watch ]:
    """Watches, the soonest due first; only user_id's when given."""
    found = [ Watch.from_record( record ) for _ , record in store.all( BUCKET_WATCHES ) ]
    found = [ watch for watch in found if user_id is None or watch.user_id == user_id ]
    far = datetime.max.replace( tzinfo=utc_now().tzinfo )
    return sorted( found , key=lambda watch: watch.next_run or far )


def watch_of( store: Store , user_id: int , trip_id: str ) -> Watch | None:
    return next( ( watch for watch in list_watches( store , user_id ) if watch.trip_id == trip_id ) , None )


def set_watch( store: Store , user_id: int , trip_id: str , enabled: bool , every_hours: int | None = None ) -> Watch:
    """Starts, changes or switches off the watch of a trip. Switching on makes
    it due now. Raises BadWatchError or WatchLimitError."""
    now = utc_now()
    hours = clean_every( every_hours )
    with store.transaction() as transaction:
        mine = [ Watch.from_record( record ) for _ , record in transaction.all( BUCKET_WATCHES ) if record[ "user_id" ] == user_id ]
        existing = next( ( watch for watch in mine if watch.trip_id == trip_id ) , None )
        if enabled and ( existing is None or not existing.enabled ) and sum( 1 for watch in mine if watch.enabled ) >= WATCHES_MAX:
            raise WatchLimitError()
        if existing is None:
            watch = Watch(
                id=encryption.url_token( 12 ) , user_id=user_id , trip_id=trip_id , enabled=enabled , every_hours=hours ,
                last_run=None , last_error="" , next_run=now if enabled else None , created_at=now , updated_at=now ,
            )
        else:
            watch = existing
            if every_hours is not None:
                watch.every_hours = hours
            if enabled and not watch.enabled:
                watch.next_run = now
            if not enabled:
                watch.next_run = None
            watch.enabled = enabled
            watch.updated_at = now
        transaction.put( BUCKET_WATCHES , watch.id , watch.to_record() )
    return watch


def due( store: Store , now: datetime , most: int ) -> list[ Watch ]:
    """Enabled watches whose time has come, the longest waiting first."""
    ready = [ watch for watch in list_watches( store ) if watch.enabled and watch.next_run is not None and watch.next_run <= now ]
    return ready[ :most ]


def finish( store: Store , watch_id: str , error: str , now: datetime | None = None ) -> Watch | None:
    """Notes that a check ran (and what went wrong, if anything): last_run is
    now and next_run is every_hours on."""
    moment = now or utc_now()

    def mutate( record: Record ) -> None:
        record[ "last_run" ] = to_iso( moment )
        record[ "last_error" ] = error[ :ERROR_MAX ]
        record[ "next_run" ] = to_iso( moment + timedelta( hours=int( record[ "every_hours" ] ) ) ) if record[ "enabled" ] else None
        record[ "updated_at" ] = to_iso( moment )

    record = store.update_value( BUCKET_WATCHES , watch_id , mutate )
    return None if record is None else Watch.from_record( record )


def claim( store: Store , watch_id: str , now: datetime , lease_minutes: int = 30 ) -> bool:
    """Pushes next_run on so another pass does not run the same watch while
    this one is running; False when it is no longer due (or gone)."""
    won = False

    def mutate( record: Record ) -> None:
        nonlocal won
        next_run = from_iso( record.get( "next_run" ) )
        if record.get( "enabled" ) and next_run is not None and next_run <= now:
            won = True
            record[ "next_run" ] = to_iso( now + timedelta( minutes=lease_minutes ) )

    return store.update_value( BUCKET_WATCHES , watch_id , mutate ) is not None and won


def sweep_watches( store: Store ) -> int:
    """Removes watches whose trip is gone for good (a deleted trip keeps its
    watch while it can still be restored), and those of accounts that have gone."""
    accounts = { user.id for user in users.list_users( store ) }
    live = { key for key , _ in store.all( BUCKET_TRIPS ) }
    return store.delete_where( BUCKET_WATCHES , lambda key , record: record[ "user_id" ] not in accounts or record[ "trip_id" ] not in live )


# A watch points at one of the original's saved trips; the copy starts without any.
register_user_data_not_copied( "watches" , "a watch belongs to one saved trip of the original account: watch the copied trips again" )
