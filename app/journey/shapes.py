"""The wire shapes of a plan: what the journey routes answer and the MCP
tools return. Built from the composer's dataclasses with msgspec.convert, so
the API reference documents every field."""
from __future__ import annotations

from typing import ClassVar , Literal

import msgspec

from app.apidocs import Reply
from app.journey.model import Itinerary


class PlaceOut( Reply ):
    """A stop, station, airport or point."""

    api_name: ClassVar[ str ] = "JourneyPlace"
    name: str
    lat: float
    lon: float
    stop_id: str = ""


class CostOut( Reply ):
    """What a leg costs, in the currency where it is paid."""

    api_name: ClassVar[ str ] = "JourneyCost"
    amount: float
    currency: str
    estimate: bool = True
    cash: bool = False


class LinkOut( Reply ):
    """Where the leg can be booked, hailed or looked up."""

    api_name: ClassVar[ str ] = "JourneyLink"
    label: str
    url: str


class OptionOut( Reply ):
    """Another way to ride the same road leg."""

    api_name: ClassVar[ str ] = "JourneyOption"
    mode: str
    seconds: float
    cost: CostOut | None = None
    links: list[ LinkOut ] = []


class LiveOut( Reply ):
    """What a live feed says about the ride: on time, late by how much, or cancelled."""

    api_name: ClassVar[ str ] = "JourneyLive"
    state: Literal[ "on_time" , "late" , "early" , "cancelled" , "scheduled" ]
    delay_minutes: float | None = None
    source: str = ""
    updated: str = ""
    note: str = ""


class LegOut( Reply ):
    """One part of a trip, in one mode."""

    api_name: ClassVar[ str ] = "JourneyLeg"
    mode: str
    family: str
    origin: PlaceOut
    destination: PlaceOut
    seconds: float
    meters: float = 0.0
    start: str = ""
    end: str = ""
    line: str = ""
    operator: str = ""
    headsign: str = ""
    source: str = ""
    coords: list[ list[ float ] ] = []
    cost: CostOut | None = None
    uncertain: bool = False
    locked: bool = False
    scheduled: bool = False
    links: list[ LinkOut ] = []
    options: list[ OptionOut ] = []
    notes: str = ""
    wait_before: float = 0.0
    number: str = ""
    live: LiveOut | None = None


class ItineraryOut( Reply ):
    """One way to make the trip, legs in order, times in UTC."""

    api_name: ClassVar[ str ] = "Itinerary"
    legs: list[ LegOut ]
    seconds: int
    waiting_seconds: int
    transfers: int
    walk_seconds: int
    hail_seconds: int
    uncertain_seconds: int
    costs: dict[ str , float ]
    cash: bool
    start: str
    end: str
    sources: list[ str ]
    warnings: list[ str ]


def itinerary_out( itinerary: Itinerary ) -> ItineraryOut:
    return msgspec.convert( itinerary.to_dict() , ItineraryOut )
