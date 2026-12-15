"""The check of a watched trip: plan the saved trip's ask again and write down
what it comes to (best time and cost of each kind of trip), what the flights
and the Amtrak trains on it cost now, and how late the train is running.

One function, check_trip, does it for the job (app/core/housekeeping.py) and
for "check now" (app/routes/watches.py). Nothing here raises for a source
that is down: the failure comes back in CheckResult.errors, and the caller
keeps it on the watch.
"""
from __future__ import annotations

import re
from dataclasses import dataclass , field
from datetime import datetime , timedelta , timezone
from typing import Any

from app.journey import coaches , compose , flights
from app.journey.booking import LONG_M , Booker
from app.journey.geo import SourceError , haversine_m , iso , parse_time
from app.journey.model import MODES , WALK , Itinerary , Leg , Place
from app.models import observations as models
from app.models.observations import Observation
from app.models.trips import Trip

RAIL_MODES = ( "rail" , "high_speed_rail" , "long_distance_rail" , "night_rail" )
# A train's delay is only worth asking for when it runs this close to now.
DELAY_WITHIN = timedelta( hours=24 )
ERRORS_MAX = 5


@dataclass
class CheckResult:
    when: str = ""
    note: str = ""
    observations: list[ Observation ] = field( default_factory=list )
    errors: list[ str ] = field( default_factory=list )

    @property
    def error( self ) -> str:
        return "; ".join( self.errors[ :ERRORS_MAX ] )


def check_time( ask: dict[ str , Any ] , itinerary: dict[ str , Any ] , now: datetime ) -> tuple[ datetime , str ]:
    """When to plan the saved trip for, and a note saying which: its own time
    when that is still ahead, else the same weekday and time in the first week
    that is."""
    own = str( ask.get( "when" ) or "" )
    if not own:
        own = str( ( itinerary.get( "end" ) if ask.get( "arrive_by" ) else itinerary.get( "start" ) ) or "" )
    try:
        moment = parse_time( own ) if own else None
    except ValueError:
        moment = None
    if moment is None:
        return now + timedelta( hours=1 ) , "planned for an hour from now: the saved trip has no time of its own"
    if moment.tzinfo is None:
        moment = moment.replace( tzinfo=timezone.utc )
    if moment > now:
        return moment , "planned for the trip's own time"
    weeks = int( ( now - moment ) / timedelta( weeks=1 ) ) + 1
    return moment + timedelta( weeks=weeks ) , "planned for the same weekday and time next week (the trip's own time has passed)"


def _best_mode( itinerary: Itinerary ) -> str:
    rides = [ leg for leg in itinerary.legs if leg.family != WALK ]
    pool = rides or itinerary.legs
    return max( pool , key=lambda leg: leg.seconds ).mode if pool else "other"


def _first_start( itinerary: Itinerary ) -> datetime | None:
    start = next( ( leg.start for leg in itinerary.legs if leg.start ) , "" )
    return parse_time( start ) if start else None


def _quote_source( source: str ) -> str:
    return source if source in models.SOURCES else "watch"


def _airport( leg_place ) -> str:
    if leg_place.stop_id and flights.by_code( leg_place.stop_id ):
        return leg_place.stop_id.upper()
    found = flights.near( leg_place.point() , most=1 )
    return found[ 0 ].code if found else ""


def _train_number( leg: Leg ) -> str:
    numbers = re.findall( r"\d+" , leg.line or "" )
    return numbers[ -1 ] if numbers else ""


def _is_amtrak( leg: Leg ) -> bool:
    return leg.mode in RAIL_MODES and "amtrak" in f"{leg.operator} {leg.line}".lower()


def check_trip(
    trip: Trip , sources: compose.Sources , keys: dict[ str , str ] , now: datetime | None = None ,
) -> CheckResult:
    """Plans the trip's ask again and gathers what it finds. Never raises
    for a source: those are in errors."""
    from app.live import amtraker , prices      # builder A's package, imported here so the app still starts without it
    from app.routes.journey import PlanRequest , _ask
    import msgspec

    now = now or datetime.now( timezone.utc )
    result = CheckResult()
    when , result.note = check_time( trip.ask , trip.itinerary , now )
    result.when = iso( when )
    try:
        ask = _ask( msgspec.convert( { **trip.ask , "when": result.when } , PlanRequest ) )
        planned = compose.plan( ask , sources )
    except Exception as error:  # noqa: BLE001 -- a check never raises
        result.errors.append( f"planning: {getattr( error , 'message' , None ) or error}" )
        return result
    origin_name , destination_name = ask.points[ 0 ].name , ask.points[ -1 ].name
    travel = when.date().isoformat()

    def add( kind: str , mode: str , origin: str , destination: str , value: float , ** more: Any ) -> None:
        more.setdefault( "notes" , result.note )
        more.setdefault( "travel_date" , travel )
        more.setdefault( "source" , "plan" )
        try:
            result.observations.append( models.build( trip.user_id , kind , mode , origin , destination , value , trip_id=trip.id , observed_at=now , ** more ) )
        except models.BadObservationError as error:
            result.errors.append( f"not recorded: {error}" )

    # What the planner found, per kind of trip, like the sweep.
    chosen: list[ Itinerary ] = []
    for kind in compose.SWEEP_KINDS:
        joined = compose._join( planned.gaps , lambda options , k=kind: next( ( item for item in options if compose._kind( item ) == k ) , None ) )
        if joined is None or compose._kind( joined ) != kind:
            continue
        chosen.append( joined )
        start = _first_start( joined )
        mode , hour = _best_mode( joined ) , ( start.astimezone( timezone.utc ).hour if start else None )
        day = start.date().isoformat() if start else travel
        add( "duration" , mode , origin_name , destination_name , round( joined.seconds ) , travel_date=day , depart_hour=hour , notes=f"{result.note}; best {kind} trip" )
        costs = joined.costs()
        estimated = all( leg.cost.estimate for leg in joined.legs if leg.cost )
        for currency , amount in costs.items():
            add( "price" , mode , origin_name , destination_name , amount , currency=currency , travel_date=day , depart_hour=hour ,
                 notes=f"{result.note}; best {kind} trip, {'estimated' if estimated else 'quoted'}" )
    if not chosen:
        problems = "; ".join( f"{problem.source}: {problem.message}" for problem in planned.problems[ :3 ] )
        result.errors.append( "the planner found no trip" + ( f" ({problems})" if problems else "" ) )

    # The legs to look at: the whole trip's, and the best of each kind's.
    legs: list[ Leg ] = []
    for itinerary in ( [ planned.trip ] if planned.trip else [] ) + chosen:
        for leg in itinerary.legs:
            if leg not in legs:
                legs.append( leg )

    seen: set[ tuple ] = set()
    for leg in legs:
        day = ( parse_time( leg.start ).date().isoformat() if leg.start else travel )
        if leg.mode == "flight":
            origin , destination = _airport( leg.origin ) , _airport( leg.destination )
            if not origin or not destination or ( "flight" , origin , destination , day ) in seen:
                continue
            seen.add( ( "flight" , origin , destination , day ) )
            try:
                quotes = prices.flight_prices( origin , destination , day , keys )
            except Exception as error:  # noqa: BLE001
                result.errors.append( f"flight prices {origin}-{destination}: {error}" )
                continue
            for quote in quotes:
                add( "price" , "flight" , origin , destination , quote.amount , currency=quote.currency , travel_date=quote.depart[ :10 ] or day ,
                     carrier=quote.carrier , number=quote.number , fare_class=quote.fare_class , source=_quote_source( quote.source ) ,
                     cached=quote.cached , link=quote.link )
        elif _is_amtrak( leg ):
            _amtrak( leg , day , now , keys , amtraker , prices , add , result , seen )
    if sources.coach_fares:
        tickets = [ ( run[ 0 ].origin , run[ -1 ].destination , run[ 0 ].start ) for itinerary in chosen + ( [ planned.trip ] if planned.trip else [] )
                    for run in coaches.runs( itinerary ) ]
        if "coach" in ask.modes:   # the trip's own ends, whichever station the planner picks this time
            tickets = [ ( gap.origin , gap.destination , result.when ) for gap in planned.gaps if not gap.fixed ] + tickets
        _coaches( sources.transitous_url , tickets , add , result , seen )
    return result


def _coaches( url: str , tickets: list[ tuple[ Place , Place , str ] ] , add: Any , result: CheckResult , seen: set[ tuple ] ) -> None:
    """The day's lowest Greyhound or FlixBus fare between the cities of each
    ticket (from, to, when); what the planned departure costs is in the trip's own."""
    for origin , destination , start in tickets:
        if haversine_m( origin.point() , destination.point() ) < LONG_M:
            continue
        booker = Booker( url , origin , destination )
        key = ( "coach" , booker.start.name , booker.end.name , booker.day( start ) )
        if key in seen:
            continue
        seen.add( key )
        try:
            low = booker.cheapest( start )
        except SourceError as error:
            result.errors.append( f"coach fares {key[ 1 ]}-{key[ 2 ]}: {error}" )
            continue
        if low:
            add( "price" , "coach" , key[ 1 ] , key[ 2 ] , low.amount , currency=low.currency , travel_date=low.depart[ :10 ] , carrier=booker.flix_name ,
                 source="coaches" , link=booker.operator( booker.flix_name , start , [] )[ 0 ].url ,
                 notes=f"{result.note}; lowest fare that day, leaving at {low.depart[ 11:16 ]} local time" )


def _amtrak( leg: Leg , day: str , now: datetime , keys: dict[ str , str ] , amtraker: Any , prices: Any , add: Any , result: CheckResult , seen: set[ tuple ] ) -> None:
    try:
        origin = amtraker.station_near( leg.origin.lat , leg.origin.lon )
        destination = amtraker.station_near( leg.destination.lat , leg.destination.lon )
    except Exception as error:  # noqa: BLE001
        result.errors.append( f"Amtrak stations: {error}" )
        return
    if origin is None or destination is None or ( "rail" , origin.code , destination.code , day ) in seen:
        return
    seen.add( ( "rail" , origin.code , destination.code , day ) )
    number = _train_number( leg )
    try:
        for quote in prices.amtrak_fares( origin.code , destination.code , day , keys ):
            add( "price" , leg.mode , origin.code , destination.code , quote.amount , currency=quote.currency , travel_date=quote.depart[ :10 ] or day ,
                 carrier=quote.carrier or "Amtrak" , number=quote.number or number , fare_class=quote.fare_class ,
                 source=_quote_source( quote.source ) , cached=quote.cached , link=quote.link )
    except Exception as error:  # noqa: BLE001
        result.errors.append( f"Amtrak fares {origin.code}-{destination.code}: {error}" )
    start = parse_time( leg.start ) if leg.start else None
    if not number or start is None or abs( start - now ) > DELAY_WITHIN:
        return
    try:
        runs = amtraker.trains( number )
    except Exception as error:  # noqa: BLE001
        result.errors.append( f"Amtrak train {number}: {error}" )
        return
    for run in runs:
        if run.delay_minutes is None:
            continue
        add( "delay" , leg.mode , origin.code , destination.code , run.delay_minutes , number=number , source="amtraker" ,
             travel_date=run.service_date or day , notes=f"{run.state} at {run.updated_at}"[ :200 ] , carrier="Amtrak" )
        break


# --- keys and sources without a request ---------------------------------------


def access_for_user( cfg , control , store , user_id: int ):
    """app.roads.access.Access for a person, as access_for( request ) works it
    out, for the job that has no request."""
    from app.models import provider_keys
    from app.models.users import get_owner_id
    from app.roads.access import Access
    from app.roads.providers import ENGINES

    owner = user_id == get_owner_id( store )
    shared = provider_keys.get_all( control , cfg.file , store )
    own = provider_keys.get_user_keys( store , user_id )
    policy = provider_keys.get_policy( control )
    found , _ = provider_keys.effective( shared , own , policy , owner )
    urls = { engine_id: getattr( cfg.file.providers , engine.url_key ) for engine_id , engine in ENGINES.items() if engine.url_key }
    own_required = frozenset() if owner else frozenset( engine_id for engine_id , mode in policy.items() if mode == provider_keys.OWN )
    return Access( keys=found , urls=urls , timeout=float( cfg.file.providers.timeout_s ) , own_required=own_required )


def data_keys_of( access ) -> dict[ str , str ]:
    """app.live.keys.data_keys for an Access."""
    try:
        from app.live.keys import data_ids
        ids = data_ids()
    except ImportError:
        ids = [ "aerodatabox" , "aviationstack" , "travelpayouts" , "serpapi" , "parsebot" ]
    return { engine_id: access.keys[ engine_id ] for engine_id in ids if access.keys.get( engine_id ) }


def overrides_of( store , user_id: int ) -> dict:
    from app.core.db import BUCKET_FARE_OVERRIDES
    from app.models import fares

    shared = fares._countries( store.get( BUCKET_FARE_OVERRIDES , fares.SHARED_KEY ) )
    own = fares._countries( store.get( BUCKET_FARE_OVERRIDES , fares.key_for( user_id ) ) )
    return fares.merged( shared , own )


def sources_and_keys( cfg , control , store , user_id: int ) -> tuple[ compose.Sources , dict[ str , str ] ]:
    from app.journey.setup import sources_from

    access = access_for_user( cfg , control , store , user_id )
    return sources_from( cfg.file.journey , access , overrides_of( store , user_id ) ) , data_keys_of( access )


def record( store , user_id: int , result: CheckResult ) -> int:
    """Stores what a check found; the count."""
    return models.record_many( store , user_id , result.observations )
