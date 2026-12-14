"""Saved trips: a planned trip kept under a name (app/models/trips.py). Everyone
has their own, and someone else's answers 404, like a key that is not yours.
Deleting is soft and restore undoes it.
"""
from __future__ import annotations

from typing import Annotated , ClassVar , Literal

import msgspec
from msgspec import Meta
from starlette.requests import Request

from app.apidocs import PATH , QUERY , Reply , route
from app.apidocs import Request as RequestType
from app.core.logs import KIND_ADMIN
from app.core.security import actor_from
from app.journey.shapes import ItineraryOut
from app.models import RestoreError
from app.models import trips as models
from app.models import users
from app.routes.admin import OkReply
from app.routes.helpers import DateTime , Dir , Page , Paged , Refused , get_store , match_rows , restore_refusal , sorted_page
from app.routes.journey import PlanRequest
from app.routes.logs import audit

NO_SUCH_TRIP = "no such trip"
NAME_ERROR = str( models.BadTripNameError() )


class TripRow( Reply ):
    """A saved trip as the list shows it: where it goes and what it comes to,
    without the legs."""

    api_name: ClassVar[ str ] = "TripSummary"
    id: str
    name: str
    notes: str
    from_name: Annotated[ str , Meta( description="The first point's name, or its coordinates when it has none." ) ]
    to_name: str
    start: Annotated[ str , Meta( description="When the trip starts, UTC." ) ]
    end: str
    seconds: int
    transfers: int
    costs: Annotated[ dict[ str , float ] , Meta( description="Total by currency." ) ]
    created_at: DateTime
    updated_at: DateTime


class Trip( TripRow ):
    """A saved trip in full: the ask that planned it (the body of POST /api/journey/plan, to plan it again) and the itinerary chosen."""

    api_name: ClassVar[ str ] = "Trip"
    ask: PlanRequest
    itinerary: ItineraryOut


def _point_name( point: dict ) -> str:
    return str( point.get( "name" ) or f"{point.get( 'lat' )}, {point.get( 'lon' )}" )


def _row_fields( trip: models.Trip ) -> dict:
    points = trip.ask.get( "points" ) or [ {} , {} ]
    itinerary = trip.itinerary
    return {
        "id": trip.id , "name": trip.name , "notes": trip.notes ,
        "from_name": _point_name( points[ 0 ] ) , "to_name": _point_name( points[ -1 ] ) ,
        "start": itinerary.get( "start" , "" ) , "end": itinerary.get( "end" , "" ) ,
        "seconds": int( itinerary.get( "seconds" , 0 ) ) , "transfers": int( itinerary.get( "transfers" , 0 ) ) ,
        "costs": dict( itinerary.get( "costs" ) or {} ) ,
        "created_at": trip.created_at.isoformat() , "updated_at": trip.updated_at.isoformat() ,
    }


def _row( trip: models.Trip ) -> TripRow:
    return msgspec.convert( _row_fields( trip ) , TripRow )


def _full( trip: models.Trip ) -> Trip:
    return msgspec.convert( _row_fields( trip ) | { "ask": trip.ask , "itinerary": trip.itinerary } , Trip )


class TripIDPath( RequestType ):
    """The trip a route under .../trips/{trip_id} acts on."""

    trip_id: Annotated[ str , PATH , Meta( description="The trip's id, from GET /api/trips (trips_list over MCP)." ) ]


def _mine( request: Request , trip_id: str ) -> models.Trip:
    """The signed-in account's own, not deleted; anything else is a 404 that
    does not say whether the id exists."""
    trip = models.get_trip( get_store( request ) , trip_id )
    if trip is None or trip.deleted or trip.user_id != actor_from( request ).user.id:
        raise Refused( 404 , NO_SUCH_TRIP )
    return trip


class ListTrips( Page ):
    q: Annotated[ str , QUERY , Meta( description="Keep trips whose name, notes, start or end contain this, in any case." ) ] = ""
    sort: Annotated[ Literal[ "name" , "from_name" , "to_name" , "start" , "seconds" , "created_at" ] , QUERY , Meta( description="Field to sort the whole list by. Rows without it go last." ) ] = ""  # type: ignore[assignment]
    dir: Dir = ""  # type: ignore[assignment]


class TripsReply( Paged ):
    trips: list[ TripRow ]


@route(
    "GET /api/trips" , summary="List your saved trips" , tag="Trips" ,
    description="Your saved trips, newest first unless sorted, a page at a time: name, from and to, start and end "
    "(UTC), duration, costs and when saved. trips_get has the legs. next is the offset of the following page, or null on "
    "the last one." ,
    mcp="trips_list" , read_only=True ,
)
def list_trips( request: Request , body: ListTrips ) -> TripsReply:
    """The caller's trips, over HTTP and as the MCP trips_list tool."""
    rows = [ _row( trip ) for trip in models.list_trips( get_store( request ) , actor_from( request ).user.id ) ]
    page = sorted_page( match_rows( rows , body.q , "name" , "notes" , "from_name" , "to_name" ) , body.sort , body.dir , body )
    return TripsReply( trips=page.pop( "rows" ) , **page )


@route(
    "GET /api/trips/{trip_id}" , summary="Get a saved trip" , tag="Trips" ,
    description="One saved trip in full: the ask that planned it (to plan it again with plan_journey) and the itinerary chosen." ,
    mcp="trips_get" , read_only=True ,
)
def get_trip( request: Request , body: TripIDPath ) -> Trip:
    """Over HTTP and as the MCP trips_get tool."""
    return _full( _mine( request , body.trip_id ) )


class CreateTrip( RequestType ):
    name: Annotated[ str , Meta( max_length=models.NAME_MAX , description="1-120 characters." , extra={ "error": NAME_ERROR } ) ]
    ask: Annotated[ PlanRequest , Meta( description="The body that was sent to POST /api/journey/plan." ) ]
    itinerary: Annotated[ ItineraryOut , Meta( description="The itinerary to keep: a trip or one of its gaps' itineraries, as the plan answered it." ) ]
    notes: Annotated[ str , Meta( max_length=models.NOTES_MAX , extra={ "error": "notes must be at most 2000 characters" } ) ] = ""


@route(
    "POST /api/trips" , summary="Save a trip" , tag="Trips" , errors=( 409 , 413 ) ,
    description="Keeps a planned trip under a name: pass the ask you planned with and the itinerary you chose. At most "
    "512 KB of both together (413 over that), and 1000 saved trips each (409)." ,
    mcp="trips_save" ,
)
def create_trip( request: Request , body: CreateTrip ) -> Trip:
    """Over HTTP and as the MCP trips_save tool."""
    ask , itinerary = msgspec.to_builtins( body.ask ) , msgspec.to_builtins( body.itinerary )
    try:
        trip = models.create_trip( get_store( request ) , actor_from( request ).user.id , body.name , ask , itinerary , body.notes )
    except models.BadTripNameError as refusal:
        raise Refused( 400 , str( refusal ) ) from None
    except models.TripTooLargeError as refusal:
        raise Refused( 413 , str( refusal ) ) from None
    except models.TripLimitError as refusal:
        raise Refused( 409 , str( refusal ) ) from None
    audit( request , KIND_ADMIN , "trip saved" , { "trip_id": trip.id } )
    return _full( trip )


class UpdateTrip( TripIDPath ):
    name: Annotated[ str , Meta( max_length=models.NAME_MAX , description="A new name, 1-120 characters." , extra={ "error": NAME_ERROR } ) ] | None = None
    notes: Annotated[ str , Meta( max_length=models.NOTES_MAX , description="New notes (empty clears them)." , extra={ "error": "notes must be at most 2000 characters" } ) ] | None = None
    expect: Annotated[ str | None , Meta( description="The name you think it has. Answers 409 if it has another." ) ] = None


@route(
    "POST /api/trips/{trip_id}/update" , summary="Rename a trip or edit its notes" , tag="Trips" , errors=( 409 , ) ,
    description="Gives one of your trips a new name and/or new notes; what is left out stays. expect, when given, is "
    "the name you think it has now; a rename made meanwhile is refused with the current name." ,
    mcp="trips_update" ,
)
def update_trip( request: Request , body: UpdateTrip ) -> Trip:
    """Over HTTP and as the MCP trips_update tool."""
    _mine( request , body.trip_id )
    try:
        trip = models.update_trip( get_store( request ) , body.trip_id , body.name , body.notes , body.expect )
    except models.BadTripNameError as refusal:
        raise Refused( 400 , str( refusal ) ) from None
    except users.RenameConflictError as refusal:
        raise Refused( 409 , str( refusal ) , name=refusal.current ) from None
    if trip is None:
        raise Refused( 404 , NO_SUCH_TRIP )
    audit( request , KIND_ADMIN , "trip updated" , { "trip_id": trip.id } )
    return _full( trip )


@route(
    "POST /api/trips/{trip_id}/delete" , summary="Delete a saved trip" ,
    bulk=True ,
    tag="Trips" ,
    description="Move one of your saved trips to the bin. It can be restored for ten minutes; after that it is gone." ,
    mcp_note="trips_restore brings it back." ,
    mcp="trips_delete" , destructive=True ,
)
def delete_trip( request: Request , body: TripIDPath ) -> OkReply:
    """Over HTTP and as the MCP trips_delete tool."""
    trip = _mine( request , body.trip_id )
    if not models.delete_trip( get_store( request ) , trip.id , actor_from( request ).user.id ):
        raise Refused( 404 , NO_SUCH_TRIP )
    audit( request , KIND_ADMIN , "trip deleted" , { "trip_id": trip.id } )
    return OkReply( ok=True )


@route(
    "POST /api/trips/{trip_id}/restore" , summary="Restore a deleted trip" ,
    bulk=True ,
    tag="Trips" ,
    description="Bring back a trip you deleted, while it is still in the bin." ,
    mcp="trips_restore" ,
)
def restore_trip( request: Request , body: TripIDPath ) -> Trip:
    """Over HTTP and as the MCP trips_restore tool."""
    store = get_store( request )
    user = actor_from( request ).user
    existing = models.get_trip( store , body.trip_id )
    if existing is None or existing.user_id != user.id:
        raise Refused( 404 , "it is not there to restore" )
    try:
        trip = models.restore_trip( store , body.trip_id , user.id , False )
    except RestoreError as refused:
        raise restore_refusal( refused ) from None
    audit( request , KIND_ADMIN , "trip restored" , { "trip_id": trip.id } )
    return _full( trip )
