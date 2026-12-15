"""The trip planner's API: plan a trip from every source at once, find the
quickest way onto the transit network from a point, and say what rides and
fares are usual where you stand.

Planning only reads: nothing is stored until the person saves a trip
(app/routes/trips.py).
"""
from __future__ import annotations

from typing import Annotated , ClassVar , Literal

import msgspec
from msgspec import Meta
from starlette.requests import Request

from app.apidocs import QUERY , Reply , route
from app.apidocs import Request as RequestType
from app.journey import compose , fares , road
from app.journey.model import MODES , Place
from app.journey.options import ride_options
from app.journey.setup import sources_for
from app.journey.shapes import CostOut , ItineraryOut , LegOut , LinkOut , PlaceOut , itinerary_out
from app.routes.helpers import Refused

Mode = Literal[ tuple( MODES ) ]  # type: ignore[valid-type]
Sort = Literal[ "fastest" , "cheapest" , "transfers" , "informal" ]
Lat = Annotated[ float , Meta( ge=-90 , le=90 , extra={ "error": "lat must be between -90 and 90" } ) ]
Lon = Annotated[ float , Meta( ge=-180 , le=180 , extra={ "error": "lon must be between -180 and 180" } ) ]


class PlaceIn( RequestType ):
    """A point on the trip: where you start, stop on the way, or end."""

    lat: Lat
    lon: Lon
    name: Annotated[ str , Meta( max_length=200 , extra={ "error": "name must be at most 200 characters" } ) ] = ""


class FixedIn( RequestType ):
    """A leg you have already decided on, between points[gap] and points[gap + 1]."""

    gap: Annotated[ int , Meta( ge=0 , le=10 , extra={ "error": "gap must be 0-10" } ) ]
    mode: Mode
    minutes: Annotated[ float , Meta( gt=0 , le=20160 , extra={ "error": "minutes must be more than 0 and at most 20160" } ) ] | None = None
    amount: Annotated[ float , Meta( ge=0 , extra={ "error": "amount must not be negative" } ) ] | None = None
    currency: Annotated[ str , Meta( max_length=3 , pattern="^([A-Z]{3})?$" , extra={ "error": "currency must be a 3-letter code" } ) ] = ""
    cash: bool = False
    notes: Annotated[ str , Meta( max_length=500 , extra={ "error": "notes must be at most 500 characters" } ) ] = ""


class PlanRequest( RequestType ):
    points: Annotated[ list[ PlaceIn ] , Meta( min_length=2 , max_length=11 , extra={ "error": "points must hold 2-11 places" } ) ]
    fixed: Annotated[ list[ FixedIn ] , Meta( max_length=10 ) ] = []
    when: Annotated[ str , Meta( max_length=40 , description="ISO 8601 time; empty for now." ) ] = ""
    arrive_by: bool = False
    modes: Annotated[ list[ Mode ] , Meta( max_length=40 , description="Modes you are willing to use; empty for all." ) ] = []
    hail: Annotated[ list[ Mode ] , Meta( max_length=12 , description="Rides to offer for road legs, preferred first; empty for what is usual there." ) ] = []
    max_access_minutes: Annotated[ int , Meta( ge=5 , le=240 , extra={ "error": "max_access_minutes must be 5-240" } ) ] = 60
    max_walk_minutes: Annotated[ int , Meta( ge=1 , le=90 , extra={ "error": "max_walk_minutes must be 1-90" } ) ] = 20
    sort: Sort = "fastest"
    count: Annotated[ int , Meta( ge=1 , le=12 , extra={ "error": "count must be 1-12" } ) ] = 6
    main: Annotated[ Literal[ "" , "train" , "bus" , "ferry" ] , Meta( description=(
        "The long ride you want: its nearest stations at each end are found, and the way to and from them planned "
        "with every other mode (local bus, ride, walk). Empty for no preference." ) ) ] = ""


class ProblemOut( Reply ):
    api_name: ClassVar[ str ] = "JourneyProblem"
    source: str
    message: str


class GapOut( Reply ):
    """One stretch of the trip, between two of its points, and the ways found to cover it."""

    api_name: ClassVar[ str ] = "JourneyGap"
    origin: PlaceOut
    destination: PlaceOut
    fixed: bool
    itineraries: list[ ItineraryOut ]


class PlanReply( Reply ):
    gaps: list[ GapOut ]
    trip: ItineraryOut | None
    problems: list[ ProblemOut ]


def _check_when( value: str ) -> str:
    if not value:
        return ""
    from app.journey.geo import iso , parse_time
    try:
        moment = parse_time( value )
    except ValueError:
        raise Refused( 400 , "when must be an ISO 8601 time" ) from None
    if moment.tzinfo is None:
        raise Refused( 400 , "when must include a time zone (Z or +hh:mm)" )
    return iso( moment )


def _ask( body: PlanRequest ) -> compose.Ask:
    points = [ Place( name=p.name or f"{p.lat:.5f}, {p.lon:.5f}" , lat=p.lat , lon=p.lon ) for p in body.points ]
    fixed = {}
    for item in body.fixed:
        if item.gap >= len( points ) - 1:
            raise Refused( 400 , "fixed gap must be less than the number of points minus one" )
        fixed[ item.gap ] = compose.Fixed( mode=item.mode , minutes=item.minutes , amount=item.amount , currency=item.currency ,
                                           cash=item.cash , notes=item.notes )
    return compose.Ask(
        points=points , fixed=fixed , when=_check_when( body.when ) , arrive_by=body.arrive_by ,
        modes=list( body.modes ) or list( MODES ) , hail=list( body.hail ) , max_access_minutes=body.max_access_minutes ,
        max_walk_minutes=body.max_walk_minutes , sort=body.sort , count=body.count , main=body.main ,
    )


def _place_out( place: Place ) -> PlaceOut:
    return PlaceOut( name=place.name , lat=place.lat , lon=place.lon , stop_id=place.stop_id )


@route(
    "POST /api/journey/plan" , summary="Plan a trip" , tag="Journey" ,
    description="Plans a trip through its points with every source at once: transit timetables (Transitous, and HERE "
    "or Google with a key), the whole way by road (taxi, rideshare, tuk-tuk, rental car...), and estimated flights, "
    "with a ride to the nearest major stops when a point is off the network. Legs in fixed are planned around as given. "
    "Times are UTC; costs are in the currency where each leg is paid, and estimate is true where nobody quoted a price." ,
    mcp_note="Each gap's itineraries are best first by sort; trip joins the best of every gap. A leg's options are other "
    "rides for the same stretch, already priced." ,
    mcp="plan_journey" , read_only=True , errors=( 400 , ) ,
)
def plan_journey( request: Request , body: PlanRequest ) -> PlanReply:
    ask = _ask( body )
    plan = compose.plan( ask , sources_for( request ) )
    return PlanReply(
        gaps=[ GapOut( origin=_place_out( gap.origin ) , destination=_place_out( gap.destination ) , fixed=gap.fixed ,
                       itineraries=[ itinerary_out( it ) for it in gap.itineraries ] ) for gap in plan.gaps ] ,
        trip=itinerary_out( plan.trip ) if plan.trip else None ,
        problems=[ ProblemOut( source=p.source , message=p.message ) for p in plan.problems ] ,
    )


class OptionsRequest( RequestType ):
    origin: PlaceIn
    destination: PlaceIn
    when: Annotated[ str , Meta( max_length=40 , description="ISO 8601 time to list departures from; empty for now." ) ] = ""
    hours: Annotated[ int , Meta( ge=1 , le=72 , extra={ "error": "hours must be 1-72" } ) ] = 24
    operator: Annotated[ str , Meta( max_length=200 , description="Who runs the leg as planned, to say where that ride is booked." ) ] = ""
    mode: Annotated[ str , Meta( max_length=40 , description="The leg's mode as planned." ) ] = ""
    planned_start: Annotated[ str , Meta( max_length=40 , description="When the leg as planned leaves, ISO 8601: the date its booking links ask for." ) ] = ""


class RideOut( Reply ):
    """One departure (or ride by road) that covers the leg, and where to book it."""

    api_name: ClassVar[ str ] = "RideOption"
    kind: Literal[ "bus" , "train" , "metro" , "ferry" , "flight" , "road" ]
    operator: str
    line: str
    itinerary: ItineraryOut
    book: list[ LinkOut ]


class OptionsReply( Reply ):
    rides: list[ RideOut ]
    book: list[ LinkOut ]
    compare: list[ LinkOut ]
    problems: list[ ProblemOut ]


@route(
    "POST /api/journey/options" , summary="Every way to ride one leg" , tag="Journey" ,
    description="Between two stops of a planned trip, every departure of every bus, train and ferry operator within hours of "
    "when (under 60 km: within 4 hours, with metros and trams), the same stretch by road, and estimated flights when it is "
    "far enough. Each ride has the links where it is booked, with the cities and date filled in where the seller's site "
    "takes them. book is where the leg as planned is booked; compare lists sites that search every operator. "
    "When nothing leaves in time, the next few departures after it are listed." ,
    mcp_note="Use it on each leg of a plan_journey itinerary. Nothing is booked: the links open the seller's site." ,
    mcp="ride_options" , read_only=True , errors=( 400 , ) ,
)
def list_ride_options( request: Request , body: OptionsRequest ) -> OptionsReply:
    ends = [ Place( name=p.name or f"{p.lat:.5f}, {p.lon:.5f}" , lat=p.lat , lon=p.lon ) for p in ( body.origin , body.destination ) ]
    found = ride_options( sources_for( request ) , ends[ 0 ] , ends[ 1 ] , when=_check_when( body.when ) , hours=body.hours ,
                          operator=body.operator , planned_start=_check_when( body.planned_start ) , mode=body.mode )

    def out( items ) -> list[ LinkOut ]:
        return [ LinkOut( label=link.label , url=link.url ) for link in items ]

    return OptionsReply(
        rides=[ RideOut( kind=ride.kind , operator=ride.operator , line=ride.line , itinerary=itinerary_out( ride.itinerary ) ,
                         book=out( ride.book ) ) for ride in found.rides ] ,
        book=out( found.book ) , compare=out( found.compare ) ,
        problems=[ ProblemOut( source=p.source , message=p.message ) for p in found.problems ] ,
    )


class NetworkRequest( RequestType ):
    lat: Lat
    lon: Lon
    name: Annotated[ str , Meta( max_length=200 ) ] = ""
    modes: Annotated[ list[ Mode ] , Meta( max_length=40 ) ] = []
    hail: Annotated[ list[ Mode ] , Meta( max_length=12 ) ] = []


class StopOut( Reply ):
    api_name: ClassVar[ str ] = "NetworkStop"
    name: str
    lat: float
    lon: float
    modes: list[ str ] = []


class HubOut( Reply ):
    api_name: ClassVar[ str ] = "NetworkHub"
    stop: StopOut
    leg: LegOut


class NetworkReply( Reply ):
    hubs: list[ HubOut ]
    problem: str = ""


@route(
    "POST /api/journey/network" , summary="Ways onto the network" , tag="Journey" ,
    description="From a point, the busiest transit stops in reach and the ride to each, quickest first: how to get "
    "back onto the mainline from wherever you are." ,
    mcp="ways_to_network" , read_only=True ,
)
def ways_to_network( request: Request , body: NetworkRequest ) -> NetworkReply:
    from app.journey.geo import SourceError
    place = Place( name=body.name or "Here" , lat=body.lat , lon=body.lon )
    ask = compose.Ask( points=[ place , place ] , modes=list( body.modes ) or list( MODES ) , hail=list( body.hail ) )
    try:
        hubs = compose.to_network( sources_for( request ) , place , ask )
    except SourceError as error:
        return NetworkReply( hubs=[] , problem=f"transit stops unavailable: {error}" )
    return NetworkReply( hubs=[ HubOut( stop=StopOut( **hub[ "stop" ] ) , leg=msgspec.convert( hub[ "leg" ] , LegOut ) )
                                for hub in hubs ] )


class LocalQuery( RequestType ):
    lat: Annotated[ float , QUERY , Meta( ge=-90 , le=90 , extra={ "error": "lat must be between -90 and 90" } ) ] = 0.0
    lon: Annotated[ float , QUERY , Meta( ge=-180 , le=180 , extra={ "error": "lon must be between -180 and 180" } ) ] = 0.0


class RateOut( Reply ):
    api_name: ClassVar[ str ] = "LocalRate"
    mode: str
    base: float
    per_km: float
    per_min: float
    minimum: float


class SampleOut( Reply ):
    api_name: ClassVar[ str ] = "LocalSample"
    mode: str
    cost: CostOut


class LocalReply( Reply ):
    country: str
    currency: str
    apps: list[ str ]
    common: list[ str ]
    rides: list[ str ]
    rates: list[ RateOut ]
    sample_5km: list[ SampleOut ]


@route(
    "GET /api/journey/local" , summary="Local rides and fares" , tag="Journey" ,
    description="What is usual at a point: its country and currency, the rideshare apps that work there, the informal "
    "rides that are common (tuk-tuks, moto-taxis, shared taxis), and the fares used to estimate them." ,
    mcp="local_rides" , read_only=True ,
)
def local_rides( request: Request , body: LocalQuery ) -> LocalReply:
    sources = sources_for( request )
    code = sources.road.country( body.lat , body.lon ) if sources.road.country else ""
    currency , rates , apps , common = fares.country( code )
    rides = list( road.default_hail( list( MODES ) , code ) )
    samples = [ ( mode , fares.estimate( mode , 5000 , road.mode_seconds( mode , 600 , 5000 ) , code , sources.road.overrides.get( code ) ) )
                for mode in rides ]
    return LocalReply(
        country=code , currency=currency , apps=list( apps ) , common=list( common ) , rides=rides ,
        rates=[ RateOut( mode=mode , base=r.base , per_km=r.per_km , per_min=r.per_min , minimum=r.minimum ) for mode , r in rates.items() ] ,
        sample_5km=[ SampleOut( mode=mode , cost=CostOut( amount=c.amount , currency=c.currency , estimate=c.estimate , cash=c.cash ) )
                     for mode , c in samples if c ] ,
    )


# --- the best time to go -----------------------------------------------------------

SWEEP_SAMPLES_MAX = 24
SWEEP_DAYS_MAX = 31


class SweepRequest( PlanRequest ):
    until: Annotated[ str , Meta( max_length=40 , description="ISO 8601 time of the last departure (or arrival) to try." ) ] = ""
    every_minutes: Annotated[ int , Meta( ge=15 , le=10080 , extra={ "error": "every_minutes must be 15-10080" } ) ] = 60


class SweepOptionOut( Reply ):
    """The best whole trip of one kind from one asked time, without its map lines."""

    api_name: ClassVar[ str ] = "SweepOption"
    kind: str
    start: str
    end: str
    seconds: int
    waiting_seconds: int
    transfers: int
    uncertain_seconds: int
    costs: dict[ str , float ]
    cost_usd: float
    modes: list[ str ]
    lines: list[ str ]


class SweepSampleOut( Reply ):
    api_name: ClassVar[ str ] = "SweepSample"
    when: str
    best: SweepOptionOut | None
    kinds: list[ SweepOptionOut ]


class SweepReply( Reply ):
    samples: list[ SweepSampleOut ]
    problems: list[ ProblemOut ]


def _sweep_option( kind: str , it ) -> SweepOptionOut:
    rides = [ leg for leg in it.legs if leg.family != "walk" ]
    data = it.to_dict()
    return SweepOptionOut(
        kind=kind , start=data[ "start" ] , end=data[ "end" ] , seconds=data[ "seconds" ] , waiting_seconds=data[ "waiting_seconds" ] ,
        transfers=data[ "transfers" ] , uncertain_seconds=data[ "uncertain_seconds" ] , costs=data[ "costs" ] ,
        cost_usd=round( fares.in_usd( data[ "costs" ] ) , 2 ) , modes=[ leg.mode for leg in rides ] ,
        lines=[ leg.line for leg in rides if leg.line ] ,
    )


@route(
    "POST /api/journey/sweep" , summary="Find the best time to go" , tag="Journey" ,
    description="Plans the same trip from every step between when and until (every every_minutes, at most "
    f"{SWEEP_SAMPLES_MAX} times, within {SWEEP_DAYS_MAX} days) and answers, for each time, the best trip by sort and the "
    "best of each kind (transit, the whole way by road, a flight), without map lines. Transit timetables are what "
    "change with the time; road times have no traffic and flights are estimates. Plan the time you pick with plan_journey." ,
    mcp="sweep_journey" , read_only=True , errors=( 400 , ) ,
)
def sweep_journey( request: Request , body: SweepRequest ) -> SweepReply:
    from datetime import timedelta
    from app.journey.geo import iso , now_iso , parse_time
    ask = _ask( body )
    start = parse_time( ask.when or now_iso() )
    if not body.until:
        raise Refused( 400 , "until is required" )
    end = parse_time( _check_when( body.until ) )
    if end <= start:
        raise Refused( 400 , "until must be after when" )
    if end - start > timedelta( days=SWEEP_DAYS_MAX ):
        raise Refused( 400 , f"until must be within {SWEEP_DAYS_MAX} days of when" )
    step = timedelta( minutes=body.every_minutes )
    count = int( ( end - start ) / step ) + 1
    if count > SWEEP_SAMPLES_MAX:
        raise Refused( 400 , f"that is {count} times to try; at most {SWEEP_SAMPLES_MAX}: try less often or a shorter span" )
    times = [ iso( start + step * i ) for i in range( count ) ]
    samples , problems = compose.sweep( ask , sources_for( request ) , times )
    return SweepReply(
        samples=[ SweepSampleOut( when=s.when , best=_sweep_option( compose._kind( s.best ) , s.best ) if s.best else None ,
                                  kinds=[ _sweep_option( kind , it ) for kind , it in s.kinds.items() ] ) for s in samples ] ,
        problems=[ ProblemOut( source=p.source , message=p.message ) for p in problems ] ,
    )
