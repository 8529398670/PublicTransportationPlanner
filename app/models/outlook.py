"""What the observations of one route say (GET /api/observations/outlook):
for prices, how much is usual and whether the latest is a good one to take;
for durations, how long it takes and when it is quickest; for delays, how
late each train runs.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from app.models.observations import Observation , same_route

# The days-ahead buckets, as ( label , first day , last day or None ).
BUCKETS: tuple[ tuple[ str , int , int | None ] , ... ] = (
    ( "0-6" , 0 , 6 ) , ( "7-13" , 7 , 13 ) , ( "14-27" , 14 , 27 ) , ( "28-55" , 28 , 55 ) , ( "56+" , 56 , None ) ,
)
# A bucket needs this many observations before its percentiles are believed.
ENOUGH = 8
# A train this many minutes behind schedule is late.
LATE_MINUTES = 15
# An earlier bucket must be this much cheaper (its median against the latest) for "wait".
WAIT_SAVING = 0.05


def percentile( values: list[ float ] , share: float ) -> float | None:
    """Linear interpolation between closest ranks; share is 0-1."""
    if not values:
        return None
    ordered = sorted( values )
    if len( ordered ) == 1:
        return ordered[ 0 ]
    position = share * ( len( ordered ) - 1 )
    low = int( position )
    high = min( low + 1 , len( ordered ) - 1 )
    return ordered[ low ] + ( ordered[ high ] - ordered[ low ] ) * ( position - low )


def median( values: list[ float ] ) -> float | None:
    return percentile( values , 0.5 )


def _round( value: float | None ) -> float | None:
    return None if value is None else round( value , 2 )


def bucket_of( days: int | None ) -> int | None:
    """The index into BUCKETS of days ahead (None for none, or in the past)."""
    if days is None or days < 0:
        return None
    for index , ( _ , first , last ) in enumerate( BUCKETS ):
        if days >= first and ( last is None or days <= last ):
            return index
    return None


def pick( rows: list[ Observation ] , kind: str , route: str , mode: str = "" , currency: str = "" ) -> tuple[ list[ Observation ] , str ]:
    """The rows of one kind on one route (and mode, when given); for prices
    only those in one currency: the one asked, else the commonest. Returns
    them with that currency."""
    found = [ row for row in rows if row.kind == kind and same_route( row.route , route ) and ( not mode or row.mode == mode ) ]
    if kind != "price":
        return found , ""
    if not currency and found:
        currency = Counter( row.currency for row in found ).most_common( 1 )[ 0 ][ 0 ]
    return [ row for row in found if row.currency == currency ] , currency


def hint( rows: list[ Observation ] ) -> str:
    """good, high, wait or not_enough_data (or typical) for the latest price."""
    dated = [ row for row in rows if bucket_of( row.days_ahead ) is not None ]
    if not dated:
        return "not_enough_data"
    latest = max( dated , key=lambda row: ( row.observed_at , row.created_at ) )
    index = bucket_of( latest.days_ahead )
    assert index is not None
    values: dict[ int , list[ float ] ] = {}
    for row in dated:
        values.setdefault( bucket_of( row.days_ahead ) , [] ).append( row.value )  # type: ignore[arg-type]
    here = values[ index ]
    if len( here ) >= ENOUGH:
        low , high = percentile( here , 0.25 ) , percentile( here , 0.75 )
        if low is not None and latest.value < low:
            return "good"
        if high is not None and latest.value > high:
            return "high"
    for earlier in range( index ):
        cheaper = values.get( earlier , [] )
        if len( cheaper ) >= ENOUGH and ( median( cheaper ) or 0 ) < latest.value * ( 1 - WAIT_SAVING ):
            return "wait"
    return "typical" if len( here ) >= ENOUGH else "not_enough_data"


def summary( rows: list[ Observation ] ) -> dict[ str , Any ]:
    """The count, typical (median), low and high (10th and 90th percentile)
    and the latest."""
    values = [ row.value for row in rows ]
    latest = max( rows , key=lambda row: ( row.observed_at , row.created_at ) , default=None )
    return {
        "count": len( rows ) , "typical": _round( median( values ) ) ,
        "low": _round( percentile( values , 0.1 ) ) , "high": _round( percentile( values , 0.9 ) ) ,
        "latest": None if latest is None else { "value": latest.value , "observed_at": latest.observed_at.isoformat() , "travel_date": latest.travel_date } ,
    }


def _grouped( rows: list[ Observation ] , key , order: list[ Any ] ) -> list[ tuple[ Any , list[ float ] ] ]:
    groups: dict[ Any , list[ float ] ] = {}
    for row in rows:
        found = key( row )
        if found is not None:
            groups.setdefault( found , [] ).append( row.value )
    return [ ( item , groups[ item ] ) for item in order if item in groups ]


def by_days_ahead( rows: list[ Observation ] ) -> list[ dict[ str , Any ] ]:
    return [ { "bucket": BUCKETS[ index ][ 0 ] , "count": len( values ) , "median": _round( median( values ) ) }
             for index , values in _grouped( rows , lambda row: bucket_of( row.days_ahead ) , list( range( len( BUCKETS ) ) ) ) ]


def by_weekday( rows: list[ Observation ] ) -> list[ dict[ str , Any ] ]:
    from datetime import date

    def weekday( row: Observation ) -> int | None:
        return date.fromisoformat( row.travel_date ).weekday() if row.travel_date else None

    return [ { "weekday": day , "count": len( values ) , "median": _round( median( values ) ) }
             for day , values in _grouped( rows , weekday , list( range( 7 ) ) ) ]


def by_hour( rows: list[ Observation ] ) -> list[ dict[ str , Any ] ]:
    return [ { "hour": hour , "count": len( values ) , "median": _round( median( values ) ) }
             for hour , values in _grouped( rows , lambda row: row.depart_hour , list( range( 24 ) ) ) ]


def by_number( rows: list[ Observation ] ) -> list[ dict[ str , Any ] ]:
    numbers = sorted( { row.number for row in rows if row.number } )
    out = []
    for number , values in _grouped( rows , lambda row: row.number or None , numbers ):
        out.append( {
            "number": number , "count": len( values ) , "median": _round( median( values ) ) ,
            "late_share": round( sum( 1 for value in values if value > LATE_MINUTES ) / len( values ) , 3 ) ,
        } )
    return out


def outlook( rows: list[ Observation ] , kind: str , route: str , mode: str = "" , currency: str = "" ) -> dict[ str , Any ]:
    """Everything the outlook says about one kind on one route."""
    chosen , used = pick( rows , kind , route , mode , currency )
    out: dict[ str , Any ] = { "route": route , "mode": mode , "kind": kind , "currency": used , **summary( chosen ) }
    out.update( { "by_days_ahead": [] , "by_weekday": [] , "by_hour": [] , "by_number": [] , "hint": "not_enough_data" } )
    if kind == "price":
        out[ "by_days_ahead" ] , out[ "by_weekday" ] = by_days_ahead( chosen ) , by_weekday( chosen )
        out[ "hint" ] = hint( chosen )
    elif kind == "duration":
        out[ "by_hour" ] , out[ "by_weekday" ] = by_hour( chosen ) , by_weekday( chosen )
    else:
        out[ "by_number" ] = by_number( chosen )
    return out
