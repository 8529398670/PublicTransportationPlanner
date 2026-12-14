"""Saved trips: a planned trip kept under a name, with the ask that produced it
(the body of POST /api/journey/plan) and the itinerary chosen (an Itinerary as
the API shows it), so it can be shown again without planning it a second time.

The two are stored as plain JSON the routes have already checked against their
wire types. Each person's own are theirs alone; deleting is soft and undone
within the usual window.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core import encryption
from app.core.db import BUCKET_TRIPS , Record , Store
from app.models import RestoreGoneError , deleted_long_ago , from_iso , mark_deleted , to_iso , unmark_deleted , utc_now
from app.models import users
from app.models.user_data import register_user_data_records

NAME_MAX = 120
NOTES_MAX = 2000
# What the ask and the itinerary may take up together, as JSON.
SIZE_MAX = 512 * 1024
# Saved trips one person may keep (deleted ones not counted).
TRIPS_MAX = 1000


class BadTripNameError( ValueError ):
    def __init__( self ) -> None:
        super().__init__( f"a trip name must be 1-{NAME_MAX} characters" )


class TripTooLargeError( ValueError ):
    def __init__( self ) -> None:
        super().__init__( f"a saved trip may hold at most {SIZE_MAX // 1024} KB" )


class TripLimitError( Exception ):
    def __init__( self ) -> None:
        super().__init__( f"you can keep at most {TRIPS_MAX} saved trips; delete some first" )


@dataclass
class Trip:
    id: str
    user_id: int
    name: str
    ask: dict[ str , Any ]
    itinerary: dict[ str , Any ]
    notes: str
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None
    deleted_by: int | None = None

    @property
    def deleted( self ) -> bool:
        return self.deleted_at is not None

    def to_record( self ) -> Record:
        return {
            "id": self.id ,
            "user_id": self.user_id ,
            "name": self.name ,
            "ask": self.ask ,
            "itinerary": self.itinerary ,
            "notes": self.notes ,
            "created_at": to_iso( self.created_at ) ,
            "updated_at": to_iso( self.updated_at ) ,
            "deleted_at": to_iso( self.deleted_at ) ,
            "deleted_by": self.deleted_by ,
        }

    @classmethod
    def from_record( cls , record: Record ) -> "Trip":
        return cls(
            id=record[ "id" ] ,
            user_id=record[ "user_id" ] ,
            name=record[ "name" ] ,
            ask=record[ "ask" ] ,
            itinerary=record[ "itinerary" ] ,
            notes=record.get( "notes" , "" ) ,
            created_at=from_iso( record[ "created_at" ] ) ,
            updated_at=from_iso( record[ "updated_at" ] ) ,
            deleted_at=from_iso( record.get( "deleted_at" ) ) ,
            deleted_by=record.get( "deleted_by" ) ,
        )


def clean_name( name: str ) -> str:
    cleaned = " ".join( name.split() )
    if not cleaned or len( cleaned ) > NAME_MAX:
        raise BadTripNameError()
    return cleaned


def check_size( ask: dict[ str , Any ] , itinerary: dict[ str , Any ] ) -> None:
    if len( json.dumps( [ ask , itinerary ] , separators=( "," , ":" ) ).encode() ) > SIZE_MAX:
        raise TripTooLargeError()


def create_trip( store: Store , user_id: int , name: str , ask: dict[ str , Any ] , itinerary: dict[ str , Any ] , notes: str = "" ) -> Trip:
    """Raises BadTripNameError, TripTooLargeError or TripLimitError."""
    cleaned = clean_name( name )
    check_size( ask , itinerary )
    now = utc_now()
    trip = Trip(
        id=encryption.url_token( 12 ) , user_id=user_id , name=cleaned , ask=ask , itinerary=itinerary ,
        notes=notes.strip() , created_at=now , updated_at=now ,
    )
    with store.transaction() as transaction:
        kept = sum( 1 for _ , record in transaction.all( BUCKET_TRIPS ) if record[ "user_id" ] == user_id and record.get( "deleted_at" ) is None )
        if kept >= TRIPS_MAX:
            raise TripLimitError()
        transaction.put( BUCKET_TRIPS , trip.id , trip.to_record() )
    return trip


def get_trip( store: Store , trip_id: str ) -> Trip | None:
    record = store.get( BUCKET_TRIPS , trip_id )
    return None if record is None else Trip.from_record( record )


def list_trips( store: Store , user_id: int | None = None ) -> list[ Trip ]:
    """Trips not deleted, newest first; only user_id's when given."""
    found = [ Trip.from_record( record ) for _ , record in store.all( BUCKET_TRIPS ) ]
    found = [ trip for trip in found if not trip.deleted and ( user_id is None or trip.user_id == user_id ) ]
    return sorted( found , key=lambda trip: trip.created_at , reverse=True )


def update_trip( store: Store , trip_id: str , name: str | None , notes: str | None , expect: str | None = None ) -> Trip | None:
    """Renames and/or changes the notes. None when there is no such trip or it
    is deleted. expect, when given, is the name the caller thinks it has:
    RenameConflictError if it is another."""
    cleaned = None if name is None else clean_name( name )
    found = False

    def mutate( record: Record ) -> None:
        nonlocal found
        if record.get( "deleted_at" ) is not None:
            return
        found = True
        if cleaned is not None:
            if expect is not None and record[ "name" ] != expect:
                raise users.RenameConflictError( record[ "name" ] )
            record[ "name" ] = cleaned
        if notes is not None:
            record[ "notes" ] = notes.strip()
        record[ "updated_at" ] = to_iso( utc_now() )

    record = store.update_value( BUCKET_TRIPS , trip_id , mutate )
    if record is None or not found:
        return None
    return Trip.from_record( record )


def delete_trip( store: Store , trip_id: str , actor_id: int ) -> bool:
    """Soft delete. False when there is none or it is already deleted."""
    found = False

    def mutate( record: Record ) -> None:
        nonlocal found
        found = record.get( "deleted_at" ) is None
        mark_deleted( record , actor_id )

    return store.update_value( BUCKET_TRIPS , trip_id , mutate ) is not None and found


def restore_trip( store: Store , trip_id: str , actor_id: int , actor_is_admin: bool ) -> Trip:
    """Undo delete_trip. Raises a RestoreError when it may not happen."""
    with store.transaction() as transaction:
        record = transaction.get( BUCKET_TRIPS , trip_id )
        if record is None:
            raise RestoreGoneError()
        unmark_deleted( record , actor_id , actor_is_admin , users.owner_id_tx( transaction ) )
        record[ "updated_at" ] = to_iso( utc_now() )
        transaction.put( BUCKET_TRIPS , trip_id , record )
    return Trip.from_record( record )


def sweep_trips( store: Store ) -> int:
    """Removes trips deleted past their undo window, and those of accounts
    that have gone."""
    accounts = { user.id for user in users.list_users( store ) }
    return store.delete_where( BUCKET_TRIPS , lambda key , record: deleted_long_ago( record ) or record[ "user_id" ] not in accounts )


# "Duplicate a person" copies a person's trips (not the deleted ones).
register_user_data_records( "trips" , BUCKET_TRIPS , name_max=NAME_MAX )
