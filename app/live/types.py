"""What the live clients return."""
from __future__ import annotations

from dataclasses import asdict , dataclass , field
from typing import Any


@dataclass
class StationTime:
    """One stop of a train run."""

    code: str
    name: str
    lat: float
    lon: float
    scheduled_arrival: str = ""
    scheduled_departure: str = ""   # ISO 8601 with offset
    arrival: str = ""
    departure: str = ""             # actual or estimated
    status: str = ""                # "Departed", "Enroute", "Station"

    def to_dict( self ) -> dict[ str , Any ]:
        return asdict( self )


@dataclass
class TrainRun:
    """One Amtrak train on one day."""

    number: str
    route: str
    origin_code: str
    destination_code: str
    service_date: str               # YYYY-MM-DD, the day it left its origin (local)
    state: str                      # "Active", "Predeparture", "Completed" ...
    delay_minutes: float | None     # at the latest passed (or next) station; + late, - early
    stations: list[ StationTime ] = field( default_factory=list )
    updated_at: str = ""
    source: str = "amtraker"

    def to_dict( self ) -> dict[ str , Any ]:
        return asdict( self )


@dataclass
class FlightSchedule:
    number: str
    airline: str
    origin: str
    destination: str                # IATA codes
    departure: str
    arrival: str                    # ISO 8601 with offset (scheduled)
    departure_estimate: str = ""
    arrival_estimate: str = ""
    delay_minutes: float | None = None
    state: str = ""
    source: str = ""

    def to_dict( self ) -> dict[ str , Any ]:
        return asdict( self )


@dataclass
class PriceQuote:
    amount: float
    currency: str
    origin: str                     # IATA codes, Amtrak station codes, or names
    destination: str
    depart: str                     # YYYY-MM-DD or ISO time
    mode: str                       # "flight" or "rail"
    carrier: str = ""
    number: str = ""
    fare_class: str = ""
    link: str = ""
    found_at: str = ""              # when the source saw this price (ISO)
    cached: bool = False            # True when the source's price may be days old
    typical_low: float | None = None
    typical_high: float | None = None
    level: str = ""                 # "low" / "typical" / "high", when given
    source: str = ""

    def to_dict( self ) -> dict[ str , Any ]:
        return asdict( self )
