"""Plans a trip from every source at once and ranks the results.

A trip is a list of points (start, any stops, end). Each gap between two
points is either fixed by the person ("tuk-tuk from here to the bus station,
cash") or planned. A planned gap asks, in parallel:

- the transit planners (Transitous, and HERE or Google when keys allow),
  with a car first and last mile so they pick the station worth getting to:
  that car becomes the ride the person hails there (taxi, tuk-tuk, ...);
- the road engines, for the whole way by taxi, rideshare, tuk-tuk, rental
  car and the rest, each priced from the local fare table;
- flights, estimated, with a ride to and from the airports, when the gap is
  long enough;
- and when no transit planner finds anything (off the network entirely),
  the bridge: a ride to the nearest major stops at each end, and transit
  between them.

Every itinerary is then timed (rides back-scheduled from the first fixed
departure), copies removed, and ranked: soonest arrival, cheapest, fewest
transfers or least informal. A source that fails only drops out, saying why.
"""
from __future__ import annotations

import concurrent.futures
from dataclasses import dataclass , field
from datetime import timedelta
from typing import Any , Callable

from app.journey import coaches , flights , road , transitous
from app.journey.fares import in_usd , ticket_guess
from app.journey.geo import SourceError , haversine_m , iso , now_iso , parse_time
from app.journey.model import FLIGHT , HAIL , MODES , TRANSIT , WALK , WATER , Cost , Itinerary , Leg , Link , Live , Place , family , live_state

SORTS = ( "fastest" , "cheapest" , "transfers" , "informal" )
_pool = concurrent.futures.ThreadPoolExecutor( max_workers=12 , thread_name_prefix="journey" )

# Another transit planner: ( origin , destination , when , arrive_by , modes ) -> itineraries.
TransitSource = Callable[ [ Place , Place , str , bool , list[ str ] ] , list[ Itinerary ] ]


@dataclass
class Fixed:
    """A leg the person has decided on: mode, and optionally how long it
    takes and what it costs, which win over any estimate."""

    mode: str
    minutes: float | None = None
    amount: float | None = None
    currency: str = ""
    cash: bool = False
    notes: str = ""


@dataclass
class Ask:
    points: list[ Place ]
    fixed: dict[ int , Fixed ] = field( default_factory=dict )
    when: str = ""
    arrive_by: bool = False
    modes: list[ str ] = field( default_factory=lambda: list( MODES ) )
    hail: list[ str ] = field( default_factory=list )   # preferred rides, in order
    max_access_minutes: int = 60
    max_walk_minutes: int = 20
    sort: str = "fastest"
    count: int = 6
    main: str = ""   # train, bus, ferry or flight: the long ride, with any way to its stations


# The long-ride choice -> the transit modes it means, and the station modes (Transitous') that serve it.
MAIN_MODES: dict[ str , tuple[ list[ str ] , set[ str ] ] ] = {
    "train": ( [ "rail" , "high_speed_rail" , "long_distance_rail" , "night_rail" ] ,
               { "RAIL" , "REGIONAL_RAIL" , "REGIONAL_FAST_RAIL" , "SUBURBAN" , "HIGHSPEED_RAIL" , "LONG_DISTANCE" , "NIGHT_RAIL" } ) ,
    "bus": ( [ "coach" , "bus" ] , { "COACH" } ) ,
    "ferry": ( [ "ferry" ] , { "FERRY" } ) ,
}
STATION_BUFFER_SECONDS = 20 * 60   # be at the station this long before the train


@dataclass
class Sources:
    transitous_url: str = transitous.DEFAULT_URL
    others: dict[ str , TransitSource ] = field( default_factory=dict )
    road: road.RoadContext = field( default_factory=road.RoadContext )
    flights: bool = True
    coach_fares: bool = False   # ask Greyhound and FlixBus what their rides cost
    timeout: float = 25.0
    data_keys: dict[ str , str ] = field( default_factory=dict )   # app/live sources: aerodatabox, travelpayouts...


@dataclass
class Problem:
    source: str
    message: str


@dataclass
class Gap:
    origin: Place
    destination: Place
    fixed: bool
    itineraries: list[ Itinerary ] = field( default_factory=list )


@dataclass
class Plan:
    gaps: list[ Gap ]
    trip: Itinerary | None
    problems: list[ Problem ]


# --- timing -------------------------------------------------------------------


def retime( itinerary: Itinerary , when: str , arrive_by: bool ) -> None:
    """Give every leg a start and end. The first leg on a timetable anchors
    the rest: rides before it are back-scheduled so they arrive in time,
    legs after follow on (a timetabled one keeps its own departure)."""
    legs = itinerary.legs
    anchor = next( ( i for i , leg in enumerate( legs ) if leg.scheduled and leg.start ) , None )
    if anchor is None:
        if arrive_by and when:
            end = parse_time( when )
            for leg in reversed( legs ):
                leg.end = iso( end )
                start = end - timedelta( seconds=leg.seconds )
                leg.start = iso( start )
                end = start - timedelta( seconds=leg.wait_before )
            return
        moment = parse_time( when or now_iso() )
        for leg in legs:
            moment += timedelta( seconds=leg.wait_before )
            leg.start = iso( moment )
            moment += timedelta( seconds=leg.seconds )
            leg.end = iso( moment )
        return
    end = parse_time( legs[ anchor ].start ) - timedelta( seconds=legs[ anchor ].wait_before )
    for leg in reversed( legs[ :anchor ] ):
        leg.end = iso( end )
        start = end - timedelta( seconds=leg.seconds )
        leg.start = iso( start )
        end = start - timedelta( seconds=leg.wait_before )
    moment = parse_time( legs[ anchor ].end or iso( parse_time( legs[ anchor ].start ) + timedelta( seconds=legs[ anchor ].seconds ) ) )
    legs[ anchor ].end = iso( moment )
    for leg in legs[ anchor + 1: ]:
        ready = moment + timedelta( seconds=leg.wait_before )
        if leg.scheduled and leg.start and parse_time( leg.start ) >= ready:
            leg.end = leg.end or iso( parse_time( leg.start ) + timedelta( seconds=leg.seconds ) )
            moment = parse_time( leg.end )
            continue
        if leg.scheduled and leg.start:
            itinerary.warnings.append( f"Tight connection before {leg.line or leg.mode}: the ride before it may run late." )
        leg.start = iso( ready )
        moment = ready + timedelta( seconds=leg.seconds )
        leg.end = iso( moment )


# --- one gap ------------------------------------------------------------------


def _hail( ask: Ask , sources: Sources , place: Place ) -> tuple[ str , ... ]:
    code = sources.road.country( place.lat , place.lon ) if sources.road.country else ""
    if ask.hail:
        return road.hail_choices( [ m for m in ask.hail if m in ask.modes ] or ask.hail , code )
    return road.default_hail( ask.modes , code )


def _transit_modes( ask: Ask ) -> list[ str ] | None:
    wanted = [ m for m in ask.modes if family( m ) in ( TRANSIT , WATER ) or m == "flight" ]
    everything = [ m for m in MODES if family( m ) in ( TRANSIT , WATER ) or m == "flight" ]
    return None if set( wanted ) >= set( everything ) else wanted


def _wrap_transit( ask: Ask , sources: Sources , found: list[ Itinerary ] , origin: Place , destination: Place ) -> list[ Itinerary ]:
    hail_start = _hail( ask , sources , origin )
    hail_end = _hail( ask , sources , destination )
    for itinerary in found:
        last = len( itinerary.legs ) - 1
        for index , leg in enumerate( itinerary.legs ):
            if leg.mode == "car":
                road.relabel( sources.road , leg , hail_end if index == last else hail_start )
    return found


def _direct_road( ask: Ask , sources: Sources , origin: Place , destination: Place ) -> list[ Itinerary ]:
    out = []
    straight = haversine_m( origin.point() , destination.point() )
    choices = _hail( ask , sources , origin )
    if choices:
        out.append( Itinerary( legs=[ road.leg( sources.road , origin , destination , choices[ 0 ] , choices=choices ) ] , sources=[ "road" ] ) )
    if "walk" in ask.modes and straight < 4000:
        out.append( Itinerary( legs=[ road.leg( sources.road , origin , destination , "walk" ) ] , sources=[ "road" ] ) )
    for mode in ( "scooter" , "bike" ):
        if mode in ask.modes and straight < 15000:
            out.append( Itinerary( legs=[ road.leg( sources.road , origin , destination , mode ) ] , sources=[ "road" ] ) )
            break
    return out


def _flights( ask: Ask , sources: Sources , origin: Place , destination: Place , when: str = "" ,
              problems_out: list | None = None ) -> list[ Itinerary ]:
    if "flight" not in ask.modes or not sources.flights:
        return []
    if haversine_m( origin.point() , destination.point() ) < flights.WORTH_FLYING_M:
        return []
    starts = flights.near( origin.point() )
    ends = flights.near( destination.point() )
    pairs = sorted( ( ( a , b ) for a in starts[ :2 ] for b in ends[ :2 ] if a.code != b.code ) ,
                    key=lambda pair: haversine_m( origin.point() , ( pair[ 0 ].lat , pair[ 0 ].lon ) )
                    + haversine_m( destination.point() , ( pair[ 1 ].lat , pair[ 1 ].lon ) ) + ( 0 if pair[ 0 ].large and pair[ 1 ].large else 40000 ) )
    out = []
    when = when or ask.when or now_iso()
    day = when[ :10 ]
    hail_start = _hail( ask , sources , origin )
    hail_end = _hail( ask , sources , destination )
    for index , ( start , end ) in enumerate( pairs[ :2 ] ):
        before , after = flights.overheads( start , end )
        legs = []
        if haversine_m( origin.point() , ( start.lat , start.lon ) ) > 500:
            legs.append( road.leg( sources.road , origin , start.place() , hail_start[ 0 ] , choices=hail_start ) )
        flight = flights.flight_leg( start , end , day )
        if sources.data_keys:
            ready = parse_time( when ) + timedelta( seconds=( legs[ 0 ].seconds if legs else 0 ) + before )
            real = _scheduled_flight( sources , start.code , end.code , ready , problems_out )
            if real is not None:
                flight = real
            elif index == 0:   # one priced pair per plan: paid searches are counted
                _price_flight( sources , flight , start.code , end.code , day , problems_out )
        flight.wait_before = before
        legs.append( flight )
        if haversine_m( destination.point() , ( end.lat , end.lon ) ) > 500:
            last = road.leg( sources.road , end.place() , destination , hail_end[ 0 ] , choices=hail_end )
            last.wait_before = after
            legs.append( last )
        timed = not flight.uncertain
        priced = flight.cost is not None and not flight.cost.estimate
        warning = ( "" if timed and priced else "Flight fares are estimates." if timed
                    else "Flight times and fares are estimates." )
        out.append( Itinerary( legs=legs , sources=[ flight.source or "flights" ] , warnings=[ warning ] if warning else [] ) )
    return out


def _scheduled_flight( sources: Sources , origin: str , destination: str , ready , problems_out: list | None ) -> Leg | None:
    """The first real scheduled flight from origin to destination leaving
    after ready, as a leg, priced when a price source has a quote for it."""
    try:
        from app.live import flights as live_flights , prices as live_prices
    except ImportError:
        return None
    found = []
    for day in sorted( { ready.date().isoformat() , ( ready + timedelta( days=1 ) ).date().isoformat() } ):
        try:
            found += live_flights.schedule( origin , destination , day , sources.data_keys )
        except SourceError as error:
            if problems_out is not None:
                problems_out.append( Problem( "flight schedules" , str( error ) ) )
            break
    found = sorted( ( f for f in found if f.departure and parse_time( f.departure ) >= ready ) , key=lambda f: parse_time( f.departure ) )
    if not found:
        return None
    pick = found[ 0 ]
    estimate = flights.flight_leg( flights.by_code( origin ) , flights.by_code( destination ) , pick.departure[ :10 ] )
    start , end = parse_time( pick.departure ) , parse_time( pick.arrival ) if pick.arrival else None
    seconds = ( end - start ).total_seconds() if end else estimate.seconds
    leg = Leg(
        mode="flight" , origin=estimate.origin , destination=estimate.destination , seconds=seconds , meters=estimate.meters ,
        start=iso( start ) , end=iso( end ) if end else "" , line=pick.number , number=pick.number , operator=pick.airline ,
        source=pick.source , coords=estimate.coords , cost=estimate.cost , links=estimate.links , scheduled=True , uncertain=False ,
        notes=f"Scheduled flight from {pick.source}." ,
    )
    if pick.delay_minutes is not None or pick.state:
        leg.live = Live( state=live_state( pick.delay_minutes , "cancel" in pick.state.lower() ) , delay_minutes=pick.delay_minutes ,
                         source=pick.source , updated=now_iso() , note=pick.state )
    _price_flight( sources , leg , origin , destination , pick.departure[ :10 ] , problems_out )
    return leg


PRICE_SOURCES = { "serpapi": "Google Flights (SerpApi)" , "travelpayouts": "Aviasales (Travelpayouts)" }


def _price_flight( sources: Sources , leg: Leg , origin: str , destination: str , day: str , problems_out: list | None ) -> None:
    """A real fare on a flight leg, from the price sources with a key: the
    fare of this very flight when the leg has a number and a source lists it,
    else the cheapest flight that day, with its number and time in the notes."""
    if not ( sources.data_keys.get( "serpapi" ) or sources.data_keys.get( "travelpayouts" ) ):
        return
    try:
        from app.live import prices as live_prices
    except ImportError:
        return
    try:
        quotes = live_prices.flight_prices( origin , destination , day , sources.data_keys )
    except SourceError as error:
        if problems_out is not None:
            problems_out.append( Problem( "flight prices" , str( error ) ) )
        return
    if not quotes:
        return
    number = ( leg.number or "" ).replace( " " , "" )
    same = [ q for q in quotes if number and q.number and q.number.replace( " " , "" ) == number ]
    quote = min( same or quotes , key=lambda q: q.amount )
    leg.cost = Cost( amount=round( quote.amount , 2 ) , currency=quote.currency , estimate=bool( quote.cached or not same ) )
    where = PRICE_SOURCES.get( quote.source , quote.source )
    if same:
        text = f"Fare from {where} for this flight"
    else:
        flight = " " . join( part for part in ( quote.carrier , quote.number ) if part )
        at = quote.depart[ 11:16 ] if len( quote.depart ) > 10 else ""
        text = f"Cheapest fare that day from {where}" + ( f": {flight}" if flight else "" ) + ( f" at {at} local time" if at else "" )
    if quote.cached:
        text += " (may be a few days old)"
    if quote.level and quote.typical_low is not None and quote.typical_high is not None:
        text += f". Google rates today's prices {quote.level} (typical {quote.typical_low:.0f}-{quote.typical_high:.0f} {quote.currency})"
    leg.notes = ( leg.notes.replace( "Estimated: check the search sites for real times and fares." , "Flight time estimated." ) + " " + text + "." ).strip()
    if quote.link:
        leg.links = [ Link( label=f"See on {where}" , url=quote.link ) ] + [ link for link in leg.links if link.url != quote.link ]


def _hub( stops: list[ dict[ str , Any ] ] , point: tuple[ float , float ] ) -> list[ Place ]:
    """The stops worth a ride to: busiest (importance) first, nearer breaking ties."""
    ranked = sorted( stops , key=lambda s: ( -float( s.get( "importance" , 0 ) ) , haversine_m( point , ( s[ "lat" ] , s[ "lon" ] ) ) ) )
    seen: set[ str ] = set()
    out = []
    for stop in ranked:
        name = stop.get( "name" , "" )
        if name and name not in seen:
            seen.add( name )
            out.append( Place( name=name , lat=float( stop[ "lat" ] ) , lon=float( stop[ "lon" ] ) , stop_id=stop.get( "stopId" , "" ) ) )
        if len( out ) >= 2:
            break
    return out


def _bridge( ask: Ask , sources: Sources , origin: Place , destination: Place ) -> list[ Itinerary ]:
    """Off the network: ride to the busiest stops near each end and take
    transit between them."""
    url = sources.transitous_url
    if not url:
        return []
    try:
        start_hubs = _hub( transitous.stops_near( url , origin.lat , origin.lon , 0.25 ) , origin.point() )
        end_hubs = _hub( transitous.stops_near( url , destination.lat , destination.lon , 0.25 ) , destination.point() )
    except SourceError:
        return []
    out = []
    for start_hub in start_hubs[ :1 ]:
        for end_hub in end_hubs[ :2 ]:
            try:
                found = transitous.plan( url , start_hub , end_hub , when=ask.when , arrive_by=ask.arrive_by ,
                                         transit_modes=_transit_modes( ask ) , car_access=False , count=2 , timeout=sources.timeout )
            except SourceError:
                continue
            for itinerary in found:
                hail_start = _hail( ask , sources , origin )
                hail_end = _hail( ask , sources , destination )
                first = road.leg( sources.road , origin , start_hub , hail_start[ 0 ] , choices=hail_start )
                last = road.leg( sources.road , end_hub , destination , hail_end[ 0 ] , choices=hail_end )
                itinerary.legs = [ first ] + itinerary.legs + [ last ]
                itinerary.sources = [ "bridge" ] + itinerary.sources
                itinerary.warnings.append( "Off the transit network: rides to and from the nearest major stops." )
                out.append( itinerary )
    return out


def _fixed_leg( sources: Sources , origin: Place , destination: Place , fixed: Fixed ) -> Leg:
    hail = ( fixed.mode , )
    leg = road.leg( sources.road , origin , destination , fixed.mode , choices=hail ) if road.is_road( fixed.mode ) else \
        Leg( mode=fixed.mode , origin=origin , destination=destination , seconds=0 , source="manual" , uncertain=True ,
             coords=[ [ origin.lat , origin.lon ] , [ destination.lat , destination.lon ] ] ,
             meters=round( haversine_m( origin.point() , destination.point() ) ) )
    if not leg.seconds:
        speed = { "ferry": 25 , "boat": 30 , "cruise": 35 , "flight": 700 }.get( fixed.mode , 40 ) / 3.6
        leg.seconds = round( leg.meters / speed )
    if fixed.minutes is not None:
        leg.seconds = round( fixed.minutes * 60 )
        leg.uncertain = False
    if fixed.amount is not None:
        leg.cost = Cost( amount=fixed.amount , currency=fixed.currency or ( leg.cost.currency if leg.cost else "USD" ) ,
                         estimate=False , cash=fixed.cash )
    elif leg.cost and fixed.cash:
        leg.cost.cash = True
    leg.locked = True
    leg.source = "manual"
    leg.notes = fixed.notes or leg.notes
    leg.options = []
    return leg


def _stations( sources: Sources , point: Place , kinds: set[ str ] , most: int = 2 ) -> list[ Place ]:
    """The nearest stations of a kind, looking further out until some are found."""
    for radius in ( 0.3 , 0.8 , 1.6 ):
        try:
            stops = transitous.stops_near( sources.transitous_url , point.lat , point.lon , radius )
        except SourceError:
            return []
        matching = [ s for s in stops if kinds & set( s.get( "modes" , [] ) ) ]
        if matching:
            matching.sort( key=lambda s: haversine_m( point.point() , ( s[ "lat" ] , s[ "lon" ] ) ) )
            out: list[ Place ] = []
            for stop in matching:
                if all( stop[ "name" ] != p.name for p in out ):
                    out.append( Place( name=stop[ "name" ] , lat=float( stop[ "lat" ] ) , lon=float( stop[ "lon" ] ) , stop_id=stop.get( "stopId" , "" ) ) )
                if len( out ) >= most:
                    break
            return out
    return []


def _access( ask: Ask , sources: Sources , origin: Place , destination: Place , when: str , arrive_by: bool ) -> list[ Itinerary ]:
    """Getting to or from a station by anything but the main ride: local
    transit, a ride, a walk. The best few, timed to meet the station."""
    sub = Ask( points=[ origin , destination ] , when=when , arrive_by=arrive_by , modes=ask.modes , hail=ask.hail ,
               max_access_minutes=ask.max_access_minutes , max_walk_minutes=ask.max_walk_minutes , sort="fastest" , count=3 )
    if haversine_m( origin.point() , destination.point() ) < 300:
        return [ Itinerary( legs=[] ) ]
    found = [ it for it in plan_gap( sub , sources , origin , destination , when , [] , trunk=False ) if _kind( it ) != "flight" ]
    # One of each: the best by local transit, and the best by road (a ride,
    # a walk), so both show however much faster one is.
    out = []
    for kind in ( "transit" , "road" ):
        best = next( ( it for it in found if _kind( it ) == kind ) , None )
        if best is not None:
            out.append( best )
    return out


def _main_ride( ask: Ask , sources: Sources , origin: Place , destination: Place , when: str ,
                problems: list[ Problem ] ) -> list[ Itinerary ]:
    """The long ride by the chosen kind between the nearest stations, with
    every way to reach them planned on its own (bus, ride, walk)."""
    modes , kinds = MAIN_MODES[ ask.main ]
    starts = _stations( sources , origin , kinds )
    ends = _stations( sources , destination , kinds , most=1 )
    if not starts or not ends:
        problems.append( Problem( "main ride" , f"no {ask.main} station found near both ends" ) )
        return []
    trunks: list[ Itinerary ] = []
    for start in starts:
        for end in ends:
            if start.name == end.name:
                continue
            try:
                found = transitous.plan( sources.transitous_url , start , end , when=when , transit_modes=modes , car_access=False ,
                                         max_walk_seconds=600 , count=2 , timeout=sources.timeout )
            except SourceError as error:
                problems.append( Problem( "main ride" , str( error ) ) )
                continue
            trunks.extend( found[ :1 ] )
    out = []
    for trunk in trunks:
        first = next( ( leg for leg in trunk.legs if leg.scheduled ) , None )
        last = next( ( leg for leg in reversed( trunk.legs ) if leg.scheduled ) , None )
        if first is None or last is None:
            continue
        board , alight = first.origin , last.destination
        trunk_legs = trunk.legs[ trunk.legs.index( first ) : trunk.legs.index( last ) + 1 ]
        leave_by = iso( parse_time( first.start ) - timedelta( seconds=STATION_BUFFER_SECONDS ) )
        before = _pool.submit( _access , ask , sources , origin , board , leave_by , True )
        after = _pool.submit( _access , ask , sources , alight , destination , last.end , False )
        try:
            befores , afters = before.result( timeout=sources.timeout * 3 ) , after.result( timeout=sources.timeout * 3 )
        except Exception as error:  # noqa: BLE001
            problems.append( Problem( "main ride" , f"getting to the station failed: {error}" ) )
            continue
        for way_in in befores:
            if way_in.legs and way_in.legs[ -1 ].end and way_in.legs[ -1 ].end > leave_by:
                continue
            for way_out in afters[ :1 ]:
                legs = [ *way_in.legs , *trunk_legs , *way_out.legs ]
                if legs:
                    out.append( _tidy( Itinerary( legs=legs , sources=sorted( { "main ride" , *trunk.sources , *way_in.sources , *way_out.sources } ) ) ) )
    return out


def plan_gap( ask: Ask , sources: Sources , origin: Place , destination: Place , when: str ,
              problems: list[ Problem ] , trunk: bool = True ) -> list[ Itinerary ]:
    jobs: dict[ str , concurrent.futures.Future ] = {}
    if trunk and ask.main in MAIN_MODES and sources.transitous_url:
        jobs[ "main ride" ] = _pool.submit( _main_ride , ask , sources , origin , destination , when , problems )
    modes = _transit_modes( ask )
    wants_transit = modes is None or bool( modes )
    car_access = any( family( m ) == HAIL or m in ( "car" , "rental_car" ) for m in ask.modes )
    if sources.transitous_url and wants_transit:
        jobs[ transitous.ID ] = _pool.submit(
            transitous.plan , sources.transitous_url , origin , destination , when=when , arrive_by=ask.arrive_by ,
            transit_modes=modes , car_access=car_access , rental_access="scooter" in ask.modes ,
            max_access_seconds=ask.max_access_minutes * 60 , max_walk_seconds=ask.max_walk_minutes * 60 , timeout=sources.timeout )
    if wants_transit:
        for name , fetch in sources.others.items():
            jobs[ name ] = _pool.submit( fetch , origin , destination , when , ask.arrive_by , ask.modes )
    jobs[ "road" ] = _pool.submit( _direct_road , ask , sources , origin , destination )
    jobs[ "flights" ] = _pool.submit( _flights , ask , sources , origin , destination , when , problems )
    found: list[ Itinerary ] = []
    transit_found = False
    for name , job in jobs.items():
        try:
            answer = job.result( timeout=sources.timeout + 10 )
        except SourceError as error:
            problems.append( Problem( name , str( error ) ) )
            continue
        except concurrent.futures.TimeoutError:
            problems.append( Problem( name , "took too long" ) )
            continue
        except Exception as error:  # noqa: BLE001 -- one source failing never sinks the plan
            problems.append( Problem( name , f"failed: {error}" ) )
            continue
        if name == "main ride":
            found.extend( answer )
            continue
        if name not in ( "road" , "flights" ):
            answer = _wrap_transit( ask , sources , answer , origin , destination )
            transit_found = transit_found or bool( answer )
            if not answer:
                problems.append( Problem( name , "no transit found for this trip" ) )
        found.extend( answer )
    if not transit_found and wants_transit and haversine_m( origin.point() , destination.point() ) > 5000:
        bridged = _bridge( ask , sources , origin , destination )
        found.extend( bridged )
    for itinerary in found:
        retime( itinerary , when , ask.arrive_by )
    found = [ it for it in found if not _pointless( it ) ]
    if trunk and sources.coach_fares:   # before ranking: the cheapest way depends on them
        problems.extend( Problem( "coach fares" , text ) for text in coaches.price( sources.transitous_url , found ) )
    if trunk and ask.main in MAIN_MODES:
        # The person asked for this kind of ride: those ways come first, with
        # their own places in the list, then the rest for comparison.
        wanted = set( MAIN_MODES[ ask.main ][ 0 ] )
        chosen = [ it for it in found if any( leg.mode in wanted for leg in it.legs ) ]
        rest = [ it for it in found if it not in chosen ]
        first = rank( chosen , ask.sort , ask.count , ask.arrive_by )[ :ask.count ]
        seen = { it.signature() for it in first }
        return first + [ it for it in rank( rest , ask.sort , max( 2 , ask.count // 2 ) , ask.arrive_by ) if it.signature() not in seen ]
    return rank( found , ask.sort , ask.count , ask.arrive_by )


# --- ranking ------------------------------------------------------------------


def _pointless( itinerary: Itinerary ) -> bool:
    """Transit that is a short hop between two long rides: the rides alone
    would do it, and the whole way by road is offered anyway."""
    if _kind( itinerary ) != "transit" or any( leg.locked for leg in itinerary.legs ):
        return False
    riding = itinerary.seconds_in( TRANSIT , WATER )
    hailing = itinerary.seconds_in( HAIL ) + sum( leg.seconds for leg in itinerary.legs if leg.mode in ( "car" , "rental_car" ) )
    rides = sum( 1 for leg in itinerary.legs if leg.family == HAIL or leg.mode in ( "car" , "rental_car" ) )
    return riding < 0.3 * ( riding + hailing ) and ( hailing > 1800 or rides >= 2 )


def _tidy( itinerary: Itinerary ) -> Itinerary:
    """Drop a transit hop of under two minutes squeezed between two rides:
    the ride goes straight through."""
    legs = itinerary.legs
    for index in range( len( legs ) - 2 , 0 , -1 ):
        before , hop , after = legs[ index - 1 ] , legs[ index ] , legs[ index + 1 ]
        if hop.family == TRANSIT and hop.seconds < 120 and before.family == HAIL and after.family == HAIL:
            before.destination = after.destination
            before.seconds += hop.seconds + after.seconds
            before.meters += hop.meters + after.meters
            before.coords = before.coords + hop.coords + after.coords
            if before.cost and after.cost and before.cost.currency == after.cost.currency:
                before.cost.amount = round( before.cost.amount + after.cost.amount , 2 )
            del legs[ index : index + 2 ]
    return itinerary


def _kind( itinerary: Itinerary ) -> str:
    families = { leg.family for leg in itinerary.legs }
    if FLIGHT in families:
        return "flight"
    if TRANSIT in families or WATER in families:
        return "transit"
    return "road"


def rank( found: list[ Itinerary ] , sort: str , count: int , arrive_by: bool = False ) -> list[ Itinerary ]:
    unique: dict[ tuple , Itinerary ] = {}
    for itinerary in found:
        key = itinerary.signature()
        if key in unique:
            unique[ key ].sources = sorted( set( unique[ key ].sources ) | set( itinerary.sources ) )
        else:
            unique[ key ] = itinerary

    def arrival( it: Itinerary ) -> float:
        if arrive_by:
            return -parse_time( it.legs[ 0 ].start ).timestamp() if it.legs and it.legs[ 0 ].start else 0.0
        return parse_time( it.legs[ -1 ].end ).timestamp() if it.legs and it.legs[ -1 ].end else it.seconds

    def price( it: Itinerary ) -> float:
        # A ticket with no known fare is not a free one.
        unknown = sum( ticket_guess( haversine_m( leg.origin.point() , leg.destination.point() ) ) for leg in it.legs
                       if leg.cost is None and leg.family in ( TRANSIT , WATER ) )
        return in_usd( it.costs() ) + unknown

    keys = {
        "fastest": lambda it: ( arrival( it ) , it.seconds ) ,
        "cheapest": lambda it: ( price( it ) , arrival( it ) ) ,
        "transfers": lambda it: ( it.transfers , arrival( it ) ) ,
        "informal": lambda it: ( it.uncertain_seconds + it.seconds_in( HAIL ) , arrival( it ) ) ,
    }
    ordered = sorted( unique.values() , key=keys.get( sort , keys[ "fastest" ] ) )
    # The same route at a later time is left out: "Replan from here" asks for later ones.
    patterns: set[ tuple ] = set()
    first_of_each = []
    for it in ordered:
        pattern = tuple( ( leg.mode , leg.line , round( leg.origin.lat , 2 ) , round( leg.origin.lon , 2 ) ) for leg in it.legs if leg.family != WALK )
        if pattern not in patterns:
            first_of_each.append( it )
        patterns.add( pattern )
    ordered = first_of_each
    picked = ordered[ :count ]
    # Always show the best of each kind (transit, the whole way by road, a
    # flight), so "or just take a taxi" is never hidden.
    for kind in ( "transit" , "road" , "flight" ):
        best = next( ( it for it in ordered if _kind( it ) == kind ) , None )
        if best is not None and best not in picked:
            picked.append( best )
    return picked


# --- the whole trip -------------------------------------------------------------


AMTRAK_LIVE_TRAINS = 6   # at most this many train numbers looked up per plan


def _amtrak_live( itineraries: list[ Itinerary ] ) -> None:
    """Amtrak trains leaving within the next day and a half get their live
    status from Amtraker: late, on time, or not left its first station yet."""
    try:
        from app.live import amtraker
    except ImportError:
        return
    now = parse_time( now_iso() )
    wanted = [ leg for it in itineraries for leg in it.legs
               if leg.family == TRANSIT and leg.number and "amtrak" in ( leg.operator or "" ).lower() and leg.start
               and timedelta( hours=-12 ) <= parse_time( leg.start ) - now <= timedelta( hours=36 ) ]
    runs: dict[ str , list ] = {}
    for leg in wanted:
        if leg.number not in runs:
            if len( runs ) >= AMTRAK_LIVE_TRAINS:
                continue
            try:
                runs[ leg.number ] = amtraker.trains( leg.number )
            except SourceError:
                runs[ leg.number ] = []
        best = None
        for run in runs[ leg.number ]:
            for station in run.stations:
                if haversine_m( ( station.lat , station.lon ) , leg.origin.point() ) > 2000 or not station.scheduled_departure:
                    continue
                gap = abs( ( parse_time( station.scheduled_departure ) - parse_time( leg.start ) ).total_seconds() )
                if gap <= 3 * 3600 and ( best is None or gap < best[ 0 ] ):
                    best = ( gap , run , station )
        if best is None:
            continue
        _gap , run , station = best
        delay = None
        if station.departure and station.scheduled_departure:
            delay = round( ( parse_time( station.departure ) - parse_time( station.scheduled_departure ) ).total_seconds() / 60 , 1 )
        elif run.state.lower() != "predeparture":
            delay = run.delay_minutes
        leg.live = Live( state=live_state( delay , "cancel" in run.state.lower() ) , delay_minutes=delay , source="amtraker" ,
                         updated=run.updated_at , note=f"Amtrak {run.number} {run.route}".strip() )


def plan( ask: Ask , sources: Sources ) -> Plan:
    problems: list[ Problem ] = []
    gaps: list[ Gap ] = []
    when = ask.when or now_iso()
    multi = len( ask.points ) > 2
    if multi and ask.arrive_by:
        problems.append( Problem( "planner" , "Arrive-by works for a trip with no stops; planned as leave-at instead." ) )
        ask.arrive_by = False
    for index , ( origin , destination ) in enumerate( zip( ask.points , ask.points[ 1: ] ) ):
        fixed = ask.fixed.get( index )
        if fixed is not None:
            leg = _fixed_leg( sources , origin , destination , fixed )
            itinerary = Itinerary( legs=[ leg ] , sources=[ "manual" ] )
            retime( itinerary , when , ask.arrive_by and not multi )
            gaps.append( Gap( origin , destination , True , [ itinerary ] ) )
        else:
            gaps.append( Gap( origin , destination , False , plan_gap( ask , sources , origin , destination , when , problems ) ) )
        best = gaps[ -1 ].itineraries[ 0 ] if gaps[ -1 ].itineraries else None
        if best and best.legs and best.legs[ -1 ].end:
            when = best.legs[ -1 ].end
    _amtrak_live( [ it for gap in gaps for it in gap.itineraries ] )
    trip = None
    if all( gap.itineraries for gap in gaps ):
        legs = [ leg for gap in gaps for leg in gap.itineraries[ 0 ].legs ]
        trip = Itinerary( legs=legs , sources=sorted( { s for gap in gaps for s in gap.itineraries[ 0 ].sources } ) ,
                          warnings=[ w for gap in gaps for w in gap.itineraries[ 0 ].warnings ] )
    return Plan( gaps=gaps , trip=trip , problems=problems )


def to_network( sources: Sources , place: Place , ask: Ask , most: int = 5 ) -> list[ dict[ str , Any ] ]:
    """The quickest ways from a point onto the network: the busiest stops in
    reach, each with the ride there."""
    if not sources.transitous_url:
        return []
    stops: list[ dict[ str , Any ] ] = []
    for radius in ( 0.15 , 0.4 , 0.9 ):
        stops = transitous.stops_near( sources.transitous_url , place.lat , place.lon , radius )
        if len( { s.get( "name" ) for s in stops } ) >= most:
            break
    # Busiest first, but a stop twice as far must be busier to rank above a near one.
    ranked = sorted( stops , key=lambda s: -float( s.get( "importance" , 0 ) )
                     / ( 1 + haversine_m( place.point() , ( s[ "lat" ] , s[ "lon" ] ) ) / 20000 ) )
    seen: set[ str ] = set()
    hubs = []
    for stop in ranked:
        if stop.get( "name" ) in seen:
            continue
        seen.add( stop.get( "name" , "" ) )
        hubs.append( stop )
        if len( hubs ) >= most:
            break
    hail = _hail( ask , sources , place )
    futures = [ _pool.submit( road.leg , sources.road , place ,
                              Place( name=h[ "name" ] , lat=float( h[ "lat" ] ) , lon=float( h[ "lon" ] ) , stop_id=h.get( "stopId" , "" ) ) ,
                              hail[ 0 ] , choices=hail ) for h in hubs ]
    out = []
    for hub , future in zip( hubs , futures ):
        leg = future.result()
        out.append( { "stop": { "name": hub[ "name" ] , "lat": hub[ "lat" ] , "lon": hub[ "lon" ] , "modes": hub.get( "modes" , [] ) } ,
                      "leg": Itinerary( legs=[ leg ] ).to_dict()[ "legs" ][ 0 ] } )
    out.sort( key=lambda item: item[ "leg" ][ "seconds" ] )
    return out


__all__ = [ "Ask" , "Fixed" , "Plan" , "Problem" , "SORTS" , "Sources" , "plan" , "to_network" , "WALK" ]


# --- the best time to go -----------------------------------------------------------

SWEEP_KINDS = ( "transit" , "road" , "flight" )
SWEEP_WORKERS = 2   # Transitous is a shared free service: be gentle


@dataclass
class Sample:
    """One asked time and, per kind, the best whole trip found from it."""

    when: str
    best: Itinerary | None
    kinds: dict[ str , Itinerary ] = field( default_factory=dict )


def _join( gaps: list[ Gap ] , pick: Callable[ [ list[ Itinerary ] ] , Itinerary | None ] ) -> Itinerary | None:
    chosen = []
    for gap in gaps:
        it = pick( gap.itineraries ) or ( gap.itineraries[ 0 ] if gap.itineraries else None )
        if it is None:
            return None
        chosen.append( it )
    return Itinerary( legs=[ leg for it in chosen for leg in it.legs ] , sources=sorted( { s for it in chosen for s in it.sources } ) ,
                      warnings=[ w for it in chosen for w in it.warnings ] )


def sweep( ask: Ask , sources: Sources , times: list[ str ] ) -> tuple[ list[ Sample ] , list[ Problem ] ]:
    """Plans the same trip leaving (or arriving) at each of times, a few at a
    time, and keeps the best trip of each kind from each: the planner's own
    answer to "when should I go?". Road and flight times barely move with the
    clock here (no traffic, estimated flights); transit is what changes."""
    from dataclasses import replace

    def one( when: str ) -> tuple[ Sample , list[ Problem ] ]:
        mine = replace( ask , when=when , fixed=dict( ask.fixed ) , points=list( ask.points ) )
        planned = plan( mine , sources )
        sample = Sample( when=when , best=planned.trip )
        for kind in SWEEP_KINDS:
            joined = _join( planned.gaps , lambda its , k=kind: next( ( it for it in its if _kind( it ) == k ) , None ) )
            if joined is not None and _kind( joined ) == kind:
                sample.kinds[ kind ] = joined
        return sample , planned.problems

    samples: list[ Sample ] = []
    problems: dict[ tuple[ str , str ] , Problem ] = {}
    with concurrent.futures.ThreadPoolExecutor( max_workers=SWEEP_WORKERS ) as pool:
        for sample , found in pool.map( one , times ):
            samples.append( sample )
            for problem in found:
                problems.setdefault( ( problem.source , problem.message ) , problem )
    return samples , list( problems.values() )
