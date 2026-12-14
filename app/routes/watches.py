"""Watching saved trips: a person asks for one of their saved trips to be
checked every so often (app/models/watches.py, the job in
app/core/housekeeping.py), or checks it right now. A check plans the trip's
ask again and records what it finds as observations
(app/journey/watching.py, app/routes/observations.py).
"""
from __future__ import annotations

from typing import Annotated , ClassVar

from msgspec import Meta
from starlette.requests import Request

from app.apidocs import Reply , route
from app.core.logs import KIND_ADMIN
from app.core.security import actor_from
from app.journey import watching
from app.journey.setup import sources_for
from app.models import trips
from app.models import watches as models
from app.routes.helpers import DateTime , Page , Paged , Refused , get_store
from app.routes.logs import audit
from app.routes.observations import Observation , _row as observation_row
from app.routes.trips import NO_SUCH_TRIP , TripIDPath

# What a "check now" sends back at most.
CHECK_ROWS_MAX = 200


class Watch( Reply ):
    """A saved trip being watched, or one that was."""

    api_name: ClassVar[ str ] = "Watch"
    id: str
    trip_id: str
    trip_name: str
    enabled: bool
    every_hours: int
    last_run: DateTime | None
    last_error: Annotated[ str , Meta( description="What went wrong in the last check, empty when nothing did." ) ]
    next_run: DateTime | None


def _watch( item: models.Watch , trip_name: str ) -> Watch:
    return Watch(
        id=item.id , trip_id=item.trip_id , trip_name=trip_name , enabled=item.enabled , every_hours=item.every_hours ,
        last_run=item.last_run.isoformat() if item.last_run else None , last_error=item.last_error ,
        next_run=item.next_run.isoformat() if item.next_run else None ,
    )


def _mine_trip( request: Request , trip_id: str ) -> trips.Trip:
    trip = trips.get_trip( get_store( request ) , trip_id )
    if trip is None or trip.deleted or trip.user_id != actor_from( request ).user.id:
        raise Refused( 404 , NO_SUCH_TRIP )
    return trip


class WatchesReply( Paged ):
    watches: list[ Watch ]


@route(
    "GET /api/watches" , summary="List the trips you watch" , tag="Prices and history" ,
    description="Your watches, the soonest due first: the saved trip, whether it is on, how often it is checked, when it "
    "last ran and what went wrong, and when it runs next. next is the offset of the following page, or null on the last one." ,
    mcp="watches_list" , read_only=True ,
)
def list_watches( request: Request , body: Page ) -> WatchesReply:
    """The caller's watches, over HTTP and as the MCP watches_list tool."""
    store = get_store( request )
    names = { trip.id: trip.name for trip in trips.list_trips( store , actor_from( request ).user.id ) }
    rows = [ _watch( item , names[ item.trip_id ] ) for item in models.list_watches( store , actor_from( request ).user.id ) if item.trip_id in names ]
    total = len( rows )
    start = min( body.offset , total )
    end = min( start + body.limit , total )
    return WatchesReply( watches=rows[ start:end ] , next=end if end < total else None , total=total )


class WatchTrip( TripIDPath ):
    every_hours: Annotated[ int , Meta( ge=models.EVERY_HOURS_MIN , le=models.EVERY_HOURS_MAX , description="Hours between checks, 6 or more. 24 when left out, or the watch's own when it has one." , extra={ "error": f"every_hours must be {models.EVERY_HOURS_MIN}-{models.EVERY_HOURS_MAX}" } ) ] | None = None


@route(
    "POST /api/trips/{trip_id}/watch" , summary="Watch a saved trip" , tag="Prices and history" , errors=( 409 , ) ,
    description="Has one of your saved trips checked every so often: its time and cost are planned again, and the fares of "
    "its flights and Amtrak trains and the delay of its train are looked up where a key allows, each time kept as observations. "
    "It is first checked within 30 minutes. At most 50 watched trips each (409)." ,
    mcp="trips_watch" ,
)
def watch_trip( request: Request , body: WatchTrip ) -> Watch:
    """Over HTTP and as the MCP trips_watch tool."""
    trip = _mine_trip( request , body.trip_id )
    try:
        item = models.set_watch( get_store( request ) , trip.user_id , trip.id , True , body.every_hours )
    except models.WatchLimitError as refusal:
        raise Refused( 409 , str( refusal ) ) from None
    except models.BadWatchError as refusal:
        raise Refused( 400 , str( refusal ) ) from None
    audit( request , KIND_ADMIN , "trip watched" , { "trip_id": trip.id } )
    return _watch( item , trip.name )


@route(
    "POST /api/trips/{trip_id}/unwatch" , summary="Stop watching a saved trip" , tag="Prices and history" ,
    description="Switches the watch of one of your saved trips off. What it recorded is kept." ,
    mcp="trips_unwatch" ,
)
def unwatch_trip( request: Request , body: TripIDPath ) -> Watch:
    """Over HTTP and as the MCP trips_unwatch tool."""
    trip = _mine_trip( request , body.trip_id )
    store = get_store( request )
    existing = models.watch_of( store , trip.user_id , trip.id )
    if existing is None:
        raise Refused( 404 , "that trip is not being watched" )
    item = models.set_watch( store , trip.user_id , trip.id , False )
    audit( request , KIND_ADMIN , "trip unwatched" , { "trip_id": trip.id } )
    return _watch( item , trip.name )


class CheckReply( Reply ):
    """What one check recorded."""

    api_name: ClassVar[ str ] = "TripCheck"
    recorded: int
    when: Annotated[ str , Meta( description="The time the trip was planned for." ) ]
    note: Annotated[ str , Meta( description="Whether that was the trip's own time or the same weekday and time next week." ) ]
    error: Annotated[ str , Meta( description="What went wrong, empty when nothing did." ) ]
    observations: list[ Observation ]


@route(
    "POST /api/trips/{trip_id}/check" , summary="Check a saved trip now" , tag="Prices and history" ,
    description="Runs one check of one of your saved trips now, which can take half a minute, and answers what it recorded. "
    "Works for a trip that is not watched; for one that is, it also sets the watch's last run and next run." ,
    mcp="trips_check" ,
)
def check_trip( request: Request , body: TripIDPath ) -> CheckReply:
    """Over HTTP and as the MCP trips_check tool."""
    trip = _mine_trip( request , body.trip_id )
    store = get_store( request )
    try:
        from app.live.keys import data_keys
        keys = data_keys( request )
    except ImportError:
        keys = {}
    result = watching.check_trip( trip , sources_for( request ) , keys )
    recorded = watching.record( store , trip.user_id , result )
    existing = models.watch_of( store , trip.user_id , trip.id )
    if existing is not None:
        models.finish( store , existing.id , result.error )
    audit( request , KIND_ADMIN , "trip checked" , { "trip_id": trip.id , "recorded": recorded } )
    return CheckReply(
        recorded=recorded , when=result.when , note=result.note , error=result.error ,
        observations=[ observation_row( item ) for item in result.observations[ :CHECK_ROWS_MAX ] ] ,
    )
