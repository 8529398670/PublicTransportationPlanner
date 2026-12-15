"""Rough fares for the rides no API prices: taxis, rideshare, tuk-tuks,
moto-taxis, shared taxis, rental cars, flights.

These are starting guesses in the local currency, always shown as estimates.
The Fares screen lets the owner (for everyone) and each person (for
themselves) replace any of them; app/models/fares.py keeps those, and
estimate() takes the overrides first.

A country not listed falls back to a price tier in US dollars.

Official city meter rates and fixed airport fares (app/journey/data/city_rates.yaml)
are looked up with city_at() and flat_fare(); taxi_price() picks, in order, the
person's own taxi fare, an official flat fare, the city meter rate, then the
country rate.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.journey.geo import haversine_m
from app.journey.model import Cost


@dataclass( frozen=True )
class Rate:
    base: float          # flag fall
    per_km: float
    per_min: float = 0.0
    minimum: float = 0.0


# How fast each road mode moves compared with a car on the same roads, and
# how long you wait for one. A moto-taxi slips through traffic; a shared
# taxi stops and waits to fill.
SPEED: dict[ str , float ] = {
    "car": 1.0 , "rental_car": 1.0 , "taxi": 1.0 , "rideshare": 1.0 , "tuk_tuk": 0.8 , "moto_taxi": 1.05 ,
    "shared_taxi": 0.75 , "hitch": 0.95 , "other": 0.85 , "scooter": 0.45 , "bike": 0.35 , "rental_bike": 0.35 , "walk": 0.09 ,
}
WAIT_SECONDS: dict[ str , float ] = {
    "taxi": 300 , "rideshare": 420 , "tuk_tuk": 180 , "moto_taxi": 180 , "shared_taxi": 900 , "hitch": 1800 ,
    "rental_car": 1800 , "other": 600 ,
}
# Usually paid in cash where they run.
CASH_MODES = frozenset( { "tuk_tuk" , "moto_taxi" , "shared_taxi" , "other" } )


def _r( base: float , km: float , minute: float = 0.0 , minimum: float = 0.0 ) -> Rate:
    return Rate( base , km , minute , minimum )


@dataclass( frozen=True )
class Country:
    currency: str
    rates: dict[ str , Rate ]
    apps: tuple[ str , ... ] = ()      # rideshare apps that work there
    hail: tuple[ str , ... ] = ()      # informal rides common there


# Tiers for countries not listed, in USD.
TIERS: dict[ str , dict[ str , Rate ] ] = {
    "high": { "taxi": _r( 4 , 2.2 , 0.5 , 10 ) , "rideshare": _r( 3 , 1.6 , 0.35 , 8 ) , "rental_car": _r( 60 , 0.25 ) ,
              "tuk_tuk": _r( 3 , 1.2 ) , "moto_taxi": _r( 2 , 0.9 ) , "shared_taxi": _r( 2 , 0.3 ) , "other": _r( 4 , 1.5 ) } ,
    "mid": { "taxi": _r( 2 , 0.8 , 0.15 , 3 ) , "rideshare": _r( 1.5 , 0.6 , 0.1 , 2.5 ) , "rental_car": _r( 35 , 0.15 ) ,
             "tuk_tuk": _r( 1 , 0.5 ) , "moto_taxi": _r( 0.7 , 0.35 ) , "shared_taxi": _r( 0.5 , 0.08 ) , "other": _r( 1.5 , 0.6 ) } ,
    "low": { "taxi": _r( 1 , 0.4 , 0.05 , 1.5 ) , "rideshare": _r( 0.8 , 0.3 , 0.05 , 1.2 ) , "rental_car": _r( 25 , 0.1 ) ,
             "tuk_tuk": _r( 0.5 , 0.25 ) , "moto_taxi": _r( 0.3 , 0.15 ) , "shared_taxi": _r( 0.3 , 0.04 ) , "other": _r( 0.8 , 0.3 ) } ,
}
HIGH_TIER = frozenset( "US CA GB IE FR DE NL BE LU AT CH DK NO SE FI IS AU NZ SG JP KR IL AE QA KW HK TW IT ES PT" . split() )
LOW_TIER = frozenset( ( "IN PK BD NP LK MM KH LA VN ID PH TH EG MA DZ TN ET KE TZ UG RW NG GH SN CI CM ZM ZW MW MZ "
                        "BO PE CO EC GT HN NI SV PY VE CU HT UZ KG TJ" ) . split() )

COUNTRIES: dict[ str , Country ] = {
    "US": Country( "USD" , { "taxi": _r( 3.5 , 1.9 , 0.5 , 8 ) , "rideshare": _r( 2.5 , 1.3 , 0.3 , 8 ) , "rental_car": _r( 55 , 0.2 ) } ,
                   ( "Uber" , "Lyft" ) ) ,
    "CA": Country( "CAD" , { "taxi": _r( 4 , 2.0 , 0.6 , 8 ) , "rideshare": _r( 3 , 1.4 , 0.35 , 8 ) , "rental_car": _r( 70 , 0.25 ) } ,
                   ( "Uber" , "Lyft" ) ) ,
    "GB": Country( "GBP" , { "taxi": _r( 3.5 , 2.0 , 0.4 , 6 ) , "rideshare": _r( 2.5 , 1.2 , 0.2 , 6 ) , "rental_car": _r( 45 , 0.2 ) } ,
                   ( "Uber" , "Bolt" , "FreeNow" ) ) ,
    "DE": Country( "EUR" , { "taxi": _r( 4.5 , 2.4 , 0.5 , 8 ) , "rideshare": _r( 3.5 , 1.6 , 0.3 , 7 ) , "rental_car": _r( 50 , 0.2 ) } ,
                   ( "Uber" , "Bolt" , "FreeNow" ) ) ,
    "FR": Country( "EUR" , { "taxi": _r( 4.2 , 1.6 , 0.6 , 8 ) , "rideshare": _r( 2.5 , 1.2 , 0.3 , 7 ) , "rental_car": _r( 45 , 0.2 ) } ,
                   ( "Uber" , "Bolt" , "G7" ) ) ,
    "ES": Country( "EUR" , { "taxi": _r( 2.5 , 1.3 , 0.4 , 5 ) , "rideshare": _r( 2 , 1.0 , 0.25 , 6 ) , "rental_car": _r( 35 , 0.15 ) } ,
                   ( "Uber" , "Cabify" , "Bolt" ) ) ,
    "IT": Country( "EUR" , { "taxi": _r( 4 , 1.5 , 0.5 , 8 ) , "rideshare": _r( 4 , 1.5 , 0.4 , 10 ) , "rental_car": _r( 40 , 0.2 ) } ,
                   ( "FreeNow" , "itTaxi" , "Uber" ) ) ,
    "PT": Country( "EUR" , { "taxi": _r( 3.3 , 0.9 , 0.25 , 4 ) , "rideshare": _r( 2 , 0.7 , 0.15 , 4 ) , "rental_car": _r( 30 , 0.15 ) } ,
                   ( "Uber" , "Bolt" ) ) ,
    "NL": Country( "EUR" , { "taxi": _r( 4.3 , 2.4 , 0.4 , 8 ) , "rideshare": _r( 3 , 1.5 , 0.3 , 7 ) , "rental_car": _r( 50 , 0.2 ) } ,
                   ( "Uber" , "Bolt" ) ) ,
    "GR": Country( "EUR" , { "taxi": _r( 1.9 , 0.9 , 0.2 , 4 ) , "rideshare": _r( 2 , 0.9 , 0.2 , 5 ) , "boat": _r( 20 , 2.0 ) ,
                             "rental_car": _r( 35 , 0.15 ) } , ( "FreeNow" , "Uber" ) ) ,
    "TR": Country( "TRY" , { "taxi": _r( 50 , 35 , 5 , 150 ) , "rideshare": _r( 50 , 35 , 5 , 150 ) , "shared_taxi": _r( 25 , 2 ) ,
                             "rental_car": _r( 1500 , 5 ) } , ( "BiTaksi" , "Uber" ) , ( "shared_taxi" , ) ) ,
    "MX": Country( "MXN" , { "taxi": _r( 15 , 10 , 2 , 50 ) , "rideshare": _r( 10 , 7 , 1.5 , 45 ) , "shared_taxi": _r( 10 , 1 ) ,
                             "rental_car": _r( 600 , 3 ) } , ( "Uber" , "DiDi" , "inDrive" ) , ( "shared_taxi" , ) ) ,
    "CO": Country( "COP" , { "taxi": _r( 4500 , 1500 , 200 , 7000 ) , "rideshare": _r( 3000 , 1300 , 200 , 7000 ) ,
                             "moto_taxi": _r( 2000 , 700 ) , "shared_taxi": _r( 2500 , 150 ) , "rental_car": _r( 150000 , 600 ) } ,
                   ( "DiDi" , "Uber" , "inDrive" , "Cabify" ) , ( "moto_taxi" , "shared_taxi" ) ) ,
    "PE": Country( "PEN" , { "taxi": _r( 5 , 1.5 , 0.2 , 8 ) , "rideshare": _r( 4 , 1.2 , 0.2 , 7 ) , "tuk_tuk": _r( 2 , 1.0 ) ,
                             "shared_taxi": _r( 2 , 0.15 ) , "rental_car": _r( 150 , 0.6 ) } ,
                   ( "Uber" , "Cabify" , "inDrive" , "DiDi" ) , ( "tuk_tuk" , "shared_taxi" ) ) ,
    "BR": Country( "BRL" , { "taxi": _r( 5.5 , 3.0 , 0.6 , 12 ) , "rideshare": _r( 3 , 1.7 , 0.3 , 8 ) , "moto_taxi": _r( 4 , 1.2 ) ,
                             "rental_car": _r( 130 , 0.5 ) } , ( "Uber" , "99" , "inDrive" ) , ( "moto_taxi" , ) ) ,
    "TH": Country( "THB" , { "taxi": _r( 35 , 7 , 2 , 35 ) , "rideshare": _r( 40 , 9 , 2 , 60 ) , "tuk_tuk": _r( 60 , 15 , 0 , 60 ) ,
                             "moto_taxi": _r( 25 , 8 , 0 , 25 ) , "shared_taxi": _r( 20 , 2 , 0 , 30 ) , "boat": _r( 300 , 60 ) ,
                             "rental_car": _r( 1000 , 3 ) , "scooter": _r( 250 , 0 ) } ,
                   ( "Grab" , "Bolt" , "LINE MAN" ) , ( "tuk_tuk" , "moto_taxi" , "shared_taxi" ) ) ,
    "VN": Country( "VND" , { "taxi": _r( 12000 , 16000 , 0 , 20000 ) , "rideshare": _r( 10000 , 13000 , 0 , 25000 ) ,
                             "moto_taxi": _r( 8000 , 5000 , 0 , 13000 ) , "rental_car": _r( 800000 , 3000 ) } ,
                   ( "Grab" , "Be" , "Xanh SM" ) , ( "moto_taxi" , ) ) ,
    "KH": Country( "USD" , { "taxi": _r( 2 , 0.8 , 0 , 3 ) , "rideshare": _r( 1 , 0.5 , 0 , 1.5 ) , "tuk_tuk": _r( 1 , 0.5 , 0 , 2 ) ,
                             "moto_taxi": _r( 0.5 , 0.3 , 0 , 1 ) } , ( "PassApp" , "Grab" , "Tada" ) , ( "tuk_tuk" , "moto_taxi" ) ) ,
    "LA": Country( "LAK" , { "taxi": _r( 20000 , 12000 ) , "tuk_tuk": _r( 15000 , 8000 , 0 , 20000 ) , "shared_taxi": _r( 10000 , 1500 ) } ,
                   ( "LOCA" , ) , ( "tuk_tuk" , "shared_taxi" ) ) ,
    "ID": Country( "IDR" , { "taxi": _r( 7500 , 6500 , 0 , 30000 ) , "rideshare": _r( 6000 , 4500 , 0 , 20000 ) ,
                             "moto_taxi": _r( 3000 , 2500 , 0 , 10000 ) , "tuk_tuk": _r( 10000 , 4000 ) , "shared_taxi": _r( 4000 , 300 ) ,
                             "boat": _r( 150000 , 15000 ) } , ( "Gojek" , "Grab" , "Maxim" ) , ( "moto_taxi" , "shared_taxi" , "tuk_tuk" ) ) ,
    "PH": Country( "PHP" , { "taxi": _r( 45 , 13.5 , 2 , 45 ) , "rideshare": _r( 50 , 15 , 2 , 80 ) , "tuk_tuk": _r( 20 , 8 , 0 , 20 ) ,
                             "moto_taxi": _r( 50 , 10 , 0 , 50 ) , "shared_taxi": _r( 13 , 1.8 , 0 , 13 ) , "boat": _r( 1500 , 100 ) } ,
                   ( "Grab" , "Angkas" , "JoyRide" ) , ( "shared_taxi" , "tuk_tuk" , "moto_taxi" ) ) ,
    "MY": Country( "MYR" , { "taxi": _r( 4 , 1.6 , 0.3 , 6 ) , "rideshare": _r( 3 , 1.2 , 0.2 , 5 ) , "rental_car": _r( 120 , 0.4 ) } ,
                   ( "Grab" , "AirAsia Ride" , "inDrive" ) ) ,
    "SG": Country( "SGD" , { "taxi": _r( 4.4 , 0.9 , 0.3 , 4.4 ) , "rideshare": _r( 3 , 0.9 , 0.25 , 6 ) } , ( "Grab" , "Gojek" , "TADA" ) ) ,
    "IN": Country( "INR" , { "taxi": _r( 50 , 18 , 1.5 , 80 ) , "rideshare": _r( 40 , 14 , 1 , 60 ) , "tuk_tuk": _r( 30 , 15 , 0 , 30 ) ,
                             "moto_taxi": _r( 20 , 7 , 0 , 25 ) , "shared_taxi": _r( 10 , 2 , 0 , 10 ) , "rental_car": _r( 2000 , 10 ) } ,
                   ( "Uber" , "Ola" , "Rapido" ) , ( "tuk_tuk" , "moto_taxi" , "shared_taxi" ) ) ,
    "LK": Country( "LKR" , { "taxi": _r( 150 , 120 , 0 , 300 ) , "tuk_tuk": _r( 100 , 100 , 0 , 150 ) , "rideshare": _r( 100 , 90 , 0 , 250 ) } ,
                   ( "PickMe" , "Uber" ) , ( "tuk_tuk" , ) ) ,
    "NP": Country( "NPR" , { "taxi": _r( 100 , 60 , 0 , 200 ) , "moto_taxi": _r( 50 , 25 ) , "tuk_tuk": _r( 30 , 20 ) } ,
                   ( "Pathao" , "inDrive" ) , ( "tuk_tuk" , "moto_taxi" ) ) ,
    "EG": Country( "EGP" , { "taxi": _r( 15 , 8 , 1 , 30 ) , "rideshare": _r( 15 , 7 , 1 , 30 ) , "tuk_tuk": _r( 10 , 10 , 0 , 15 ) ,
                             "shared_taxi": _r( 8 , 1 ) , "boat": _r( 200 , 50 ) } , ( "Uber" , "Careem" , "inDrive" , "DiDi" ) ,
                   ( "tuk_tuk" , "shared_taxi" ) ) ,
    "MA": Country( "MAD" , { "taxi": _r( 7 , 4 , 0 , 10 ) , "shared_taxi": _r( 10 , 0.6 ) , "rideshare": _r( 10 , 5 , 0 , 20 ) } ,
                   ( "inDrive" , "Careem" , "Heetch" ) , ( "shared_taxi" , ) ) ,
    "KE": Country( "KES" , { "taxi": _r( 200 , 80 , 4 , 300 ) , "rideshare": _r( 100 , 40 , 3 , 200 ) , "tuk_tuk": _r( 100 , 40 ) ,
                             "moto_taxi": _r( 50 , 30 , 0 , 50 ) , "shared_taxi": _r( 50 , 5 ) } , ( "Uber" , "Bolt" , "Little" , "Faras" ) ,
                   ( "moto_taxi" , "shared_taxi" , "tuk_tuk" ) ) ,
    "TZ": Country( "TZS" , { "taxi": _r( 3000 , 1500 ) , "rideshare": _r( 2000 , 900 , 0 , 3500 ) , "tuk_tuk": _r( 1500 , 700 ) ,
                             "moto_taxi": _r( 1000 , 500 ) , "shared_taxi": _r( 500 , 40 ) , "boat": _r( 20000 , 2000 ) } ,
                   ( "Uber" , "Bolt" ) , ( "moto_taxi" , "tuk_tuk" , "shared_taxi" ) ) ,
    "NG": Country( "NGN" , { "taxi": _r( 1000 , 500 , 20 , 1500 ) , "rideshare": _r( 700 , 300 , 20 , 1500 ) , "tuk_tuk": _r( 300 , 150 ) ,
                             "moto_taxi": _r( 300 , 150 ) , "shared_taxi": _r( 200 , 30 ) } , ( "Uber" , "Bolt" , "inDrive" ) ,
                   ( "tuk_tuk" , "moto_taxi" , "shared_taxi" ) ) ,
    "ZA": Country( "ZAR" , { "taxi": _r( 20 , 14 , 1 , 50 ) , "rideshare": _r( 10 , 8 , 1 , 35 ) , "shared_taxi": _r( 15 , 0.6 ) ,
                             "rental_car": _r( 450 , 2 ) } , ( "Uber" , "Bolt" , "inDrive" ) , ( "shared_taxi" , ) ) ,
    "JP": Country( "JPY" , { "taxi": _r( 500 , 400 , 80 , 500 ) , "rideshare": _r( 500 , 400 , 80 , 500 ) , "rental_car": _r( 8000 , 20 ) } ,
                   ( "GO" , "Uber" , "DiDi" ) ) ,
    "CN": Country( "CNY" , { "taxi": _r( 13 , 2.5 , 0.5 , 13 ) , "rideshare": _r( 10 , 2 , 0.4 , 10 ) , "moto_taxi": _r( 5 , 2 ) } ,
                   ( "DiDi" , "Gaode/Amap" ) , ( "moto_taxi" , ) ) ,
    "AU": Country( "AUD" , { "taxi": _r( 4.5 , 2.3 , 0.8 , 10 ) , "rideshare": _r( 3 , 1.5 , 0.4 , 10 ) , "rental_car": _r( 70 , 0.25 ) } ,
                   ( "Uber" , "DiDi" , "Ola" ) ) ,
    "NZ": Country( "NZD" , { "taxi": _r( 4 , 3.0 , 0.8 , 10 ) , "rideshare": _r( 3 , 1.8 , 0.4 , 10 ) , "rental_car": _r( 60 , 0.2 ) } ,
                   ( "Uber" , "DiDi" , "Ola" ) ) ,
    "AE": Country( "AED" , { "taxi": _r( 12 , 2.2 , 0.5 , 12 ) , "rideshare": _r( 12 , 2.0 , 0.5 , 20 ) , "boat": _r( 2 , 0.2 ) } ,
                   ( "Careem" , "Uber" ) ) ,
}

# Rough US dollars per unit, only to rank "cheapest" across currencies. Never
# shown as a price.
USD_PER: dict[ str , float ] = {
    "USD": 1.0 , "CAD": 0.72 , "GBP": 1.27 , "EUR": 1.08 , "TRY": 0.029 , "MXN": 0.055 , "COP": 0.00025 , "PEN": 0.27 ,
    "BRL": 0.18 , "THB": 0.029 , "VND": 0.00004 , "LAK": 0.000046 , "IDR": 0.000063 , "PHP": 0.017 , "MYR": 0.22 ,
    "SGD": 0.75 , "INR": 0.012 , "LKR": 0.0034 , "NPR": 0.0074 , "EGP": 0.02 , "MAD": 0.1 , "KES": 0.0078 ,
    "TZS": 0.00038 , "NGN": 0.00065 , "ZAR": 0.055 , "JPY": 0.0067 , "CNY": 0.14 , "AUD": 0.65 , "NZD": 0.6 , "AED": 0.27 ,
}


def in_usd( costs: dict[ str , float ] ) -> float:
    return sum( amount * USD_PER.get( currency , 1.0 ) for currency , amount in costs.items() )


TICKET_USD = _r( 1 , 0.10 )    # a bus, train or ferry ticket nobody quoted, only to rank by


def ticket_guess( meters: float ) -> float:
    return TICKET_USD.base + TICKET_USD.per_km * meters / 1000


FLIGHT_USD = _r( 60 , 0.11 )   # a one-way economy guess: base plus per km
FLIGHT_USD_LONG = _r( 250 , 0.06 )


def country( code: str ) -> tuple[ str , dict[ str , Rate ] , tuple[ str , ... ] , tuple[ str , ... ] ]:
    """currency, rates by mode, rideshare apps, common informal rides."""
    known = COUNTRIES.get( code.upper() )
    if known:
        tier = TIERS[ "high" if code.upper() in HIGH_TIER else "low" if code.upper() in LOW_TIER else "mid" ]
        if known.currency == "USD" or not known.rates:
            rates = tier | known.rates
        else:
            rates = dict( known.rates )
        return known.currency , rates , known.apps , known.hail
    tier = "high" if code.upper() in HIGH_TIER else "low" if code.upper() in LOW_TIER else "mid"
    hail = ( "tuk_tuk" , "moto_taxi" , "shared_taxi" ) if tier == "low" else ()
    return "USD" , dict( TIERS[ tier ] ) , ( "Uber" , "Bolt" , "inDrive" ) , hail


def estimate( mode: str , meters: float , seconds: float , code: str , overrides: dict[ str , Any ] | None = None ) -> Cost | None:
    """What a road ride of this length should cost where it starts. Overrides
    are {currency, rates: {mode: {base, per_km, per_min, minimum}}}."""
    if mode in ( "walk" , "car" , "bike" ):
        return None
    currency , rates , _apps , _hail = country( code )
    if overrides:
        if overrides.get( "currency" ):
            currency = overrides[ "currency" ]
        for name , raw in ( overrides.get( "rates" ) or {} ).items():
            rates[ name ] = Rate( float( raw.get( "base" , 0 ) ) , float( raw.get( "per_km" , 0 ) ) ,
                                  float( raw.get( "per_min" , 0 ) ) , float( raw.get( "minimum" , 0 ) ) )
    rate = rates.get( mode ) or rates.get( "taxi" if mode in ( "rideshare" , "hitch" , "other" ) else "other" )
    if mode == "hitch":
        return Cost( amount=0.0 , currency=currency , estimate=True , cash=True )
    if rate is None:
        return None
    if mode == "rental_car":
        days = max( 1 , int( seconds // 86400 ) + 1 )
        amount = rate.base * days + rate.per_km * meters / 1000
    else:
        amount = rate.base + rate.per_km * meters / 1000 + rate.per_min * seconds / 60
    amount = max( amount , rate.minimum )
    return Cost( amount=_round( amount ) , currency=currency , estimate=True , cash=mode in CASH_MODES )


def flight_cost( meters: float ) -> Cost:
    rate = FLIGHT_USD_LONG if meters > 4000_000 else FLIGHT_USD
    return Cost( amount=_round( rate.base + rate.per_km * meters / 1000 ) , currency="USD" , estimate=True )


def _round( amount: float ) -> float:
    if amount >= 1000:
        return float( round( amount , -1 if amount < 100000 else -2 ) )
    if amount >= 20:
        return float( round( amount ) )
    return round( amount , 2 )


# --- Official city taxi rates ------------------------------------------------

CITY_RATES_FILE = Path( __file__ ).parent / "data" / "city_rates.yaml"
# A meter charges its waiting rate only while the car is slow or stopped. Charge it
# for this share of a ride, not all of it.
TIME_SHARE = 0.3
# A trip only uses a city's meter when it ends within this many radii of its centre.
TRIP_REACH = 1.5

Circle = tuple[ float , float , float ]   # lat, lon, radius in km


@dataclass( frozen=True )
class CityRate:
    id: str
    name: str
    country: str
    lat: float
    lon: float
    radius_km: float
    currency: str
    rate: Rate
    included_km: float
    tiers: tuple[ tuple[ float , float ] , ... ]
    extras: float
    confidence: str
    surcharges: str
    notes: str
    source: str
    effective: str
    checked: str


@dataclass( frozen=True )
class FlatFare:
    name: str
    origin: tuple[ Circle , ... ]
    destination: tuple[ Circle , ... ]
    amount: float
    plus: float
    currency: str
    notes: str
    source: str
    effective: str
    checked: str


CITY_FIELDS = ( "id" , "name" , "country" , "lat" , "lon" , "radius_km" , "currency" , "rate" , "source" , "effective" , "checked" )
RATE_FIELDS = ( "base" , "per_km" , "per_min" , "minimum" )
FLAT_FIELDS = ( "name" , "from" , "to" , "amount" , "currency" , "source" , "effective" , "checked" )


def _circles( raw: Any , where: str ) -> tuple[ Circle , ... ]:
    items = raw if isinstance( raw , list ) else [ raw ]
    out = []
    for item in items:
        if not isinstance( item , dict ) or not all( key in item for key in ( "lat" , "lon" , "radius_km" ) ):
            raise ValueError( f"{where}: a place needs lat, lon and radius_km" )
        out.append( ( float( item[ "lat" ] ) , float( item[ "lon" ] ) , float( item[ "radius_km" ] ) ) )
    if not out:
        raise ValueError( f"{where}: no places" )
    return tuple( out )


def _text( value: Any ) -> str:
    return str( value ) if value is not None else ""


def parse_city_rates( data: Any ) -> tuple[ tuple[ CityRate , ... ] , tuple[ FlatFare , ... ] ]:
    """The cities and flat fares of a city_rates.yaml document. Raises ValueError
    naming the entry when a field is missing."""
    if not isinstance( data , dict ):
        raise ValueError( "city rates: expected a mapping" )
    cities = []
    for raw in data.get( "cities" ) or []:
        name = _text( raw.get( "id" ) or raw.get( "name" ) )
        missing = [ key for key in CITY_FIELDS if raw.get( key ) in ( None , "" ) ]
        if missing:
            raise ValueError( f"city {name}: missing {', '.join( missing )}" )
        rate = raw[ "rate" ]
        absent = [ key for key in RATE_FIELDS if key not in rate ]
        if absent:
            raise ValueError( f"city {name}: rate is missing {', '.join( absent )}" )
        tiers = tuple( sorted( ( float( tier[ "from_km" ] ) , float( tier[ "per_km" ] ) ) for tier in rate.get( "tiers" ) or [] ) )
        cities.append( CityRate(
            id=raw[ "id" ] , name=raw[ "name" ] , country=str( raw[ "country" ] ).upper() , lat=float( raw[ "lat" ] ) , lon=float( raw[ "lon" ] ) ,
            radius_km=float( raw[ "radius_km" ] ) , currency=raw[ "currency" ] ,
            rate=Rate( float( rate[ "base" ] ) , float( rate[ "per_km" ] ) , float( rate[ "per_min" ] ) , float( rate[ "minimum" ] ) ) ,
            included_km=float( rate.get( "included_km" ) or 0 ) , tiers=tiers , extras=float( rate.get( "extras" ) or 0 ) ,
            confidence=_text( raw.get( "confidence" ) or "official" ) , surcharges=_text( raw.get( "surcharges" ) ) , notes=_text( raw.get( "notes" ) ) ,
            source=raw[ "source" ] , effective=_text( raw[ "effective" ] ) , checked=_text( raw[ "checked" ] ) ,
        ) )
    flats = []
    for raw in data.get( "flat_fares" ) or []:
        name = _text( raw.get( "name" ) )
        missing = [ key for key in FLAT_FIELDS if raw.get( key ) in ( None , "" ) ]
        if missing:
            raise ValueError( f"flat fare {name}: missing {', '.join( missing )}" )
        flats.append( FlatFare(
            name=name , origin=_circles( raw[ "from" ] , f"flat fare {name}: from" ) , destination=_circles( raw[ "to" ] , f"flat fare {name}: to" ) ,
            amount=float( raw[ "amount" ] ) , plus=float( raw.get( "plus" ) or 0 ) , currency=raw[ "currency" ] , notes=_text( raw.get( "notes" ) ) ,
            source=raw[ "source" ] , effective=_text( raw[ "effective" ] ) , checked=_text( raw[ "checked" ] ) ,
        ) )
    return tuple( cities ) , tuple( flats )


def load_city_rates( path: Path | None = None ) -> tuple[ tuple[ CityRate , ... ] , tuple[ FlatFare , ... ] ]:
    with open( path or CITY_RATES_FILE , encoding="utf-8" ) as handle:
        return parse_city_rates( yaml.safe_load( handle ) )


@lru_cache( maxsize=1 )
def _city_data() -> tuple[ tuple[ CityRate , ... ] , tuple[ FlatFare , ... ] ]:
    """Read once. A missing or broken file means no city rates, never a failed plan."""
    try:
        return load_city_rates()
    except ( OSError , ValueError , KeyError , TypeError , yaml.YAMLError ):
        return ( () , () )


def cities() -> tuple[ CityRate , ... ]:
    return _city_data()[ 0 ]


def flat_fares() -> tuple[ FlatFare , ... ]:
    return _city_data()[ 1 ]


def city_at( lat: float , lon: float ) -> CityRate | None:
    """The city whose official meter rate covers this point (the nearest centre
    when two overlap)."""
    best: tuple[ float , CityRate ] | None = None
    for city in cities():
        away = haversine_m( ( lat , lon ) , ( city.lat , city.lon ) )
        if away <= city.radius_km * 1000 and ( best is None or away < best[ 0 ] ):
            best = ( away , city )
    return best[ 1 ] if best else None


def _inside( point: tuple[ float , float ] , circles: tuple[ Circle , ... ] ) -> float | None:
    """The distance in metres to the nearest centre of the circles holding the point, or None."""
    best = None
    for lat , lon , radius in circles:
        away = haversine_m( point , ( lat , lon ) )
        if away <= radius * 1000 and ( best is None or away < best ):
            best = away
    return best


def flat_fare( a: tuple[ float , float ] , b: tuple[ float , float ] ) -> FlatFare | None:
    """An official fixed fare between two points (airport and city, either way)."""
    best: tuple[ float , FlatFare ] | None = None
    for flat in flat_fares():
        near = None
        for start , end in ( ( a , b ) , ( b , a ) ):
            first = _inside( start , flat.origin )
            second = _inside( end , flat.destination )
            if first is not None and second is not None and ( near is None or first + second < near ):
                near = first + second
        if near is not None and ( best is None or near < best[ 0 ] ):
            best = ( near , flat )
    return best[ 1 ] if best else None


def _distance_charge( city: CityRate , km: float ) -> float:
    steps = city.tiers or ( ( 0.0 , city.rate.per_km ) , )
    total = 0.0
    for index , ( start , per_km ) in enumerate( steps ):
        end = steps[ index + 1 ][ 0 ] if index + 1 < len( steps ) else float( "inf" )
        low = max( start , city.included_km )
        high = min( end , km )
        if high > low:
            total += ( high - low ) * per_km
    return total


def city_cost( city: CityRate , meters: float , seconds: float ) -> Cost:
    """What the city's meter reads for a ride: the flag fall, the distance, the
    waiting rate for the share of the ride spent slow, the always-charged
    surcharges, and at least the minimum."""
    amount = city.rate.base + city.extras + _distance_charge( city , meters / 1000 ) + city.rate.per_min * TIME_SHARE * seconds / 60
    return Cost( amount=_round( max( amount , city.rate.minimum ) ) , currency=city.currency , estimate=True )


def flat_cost( flat: FlatFare ) -> Cost:
    return Cost( amount=round( flat.amount + flat.plus , 2 ) , currency=flat.currency , estimate=True )


def _money( amount: float ) -> str:
    return f"{amount:,.2f}" if amount != int( amount ) else f"{int( amount ):,}"


def flat_note( flat: FlatFare ) -> str:
    extra = f" plus {_money( flat.plus )} in surcharges" if flat.plus else ""
    return f"Official flat fare, {flat.name}: {_money( flat.amount )} {flat.currency}{extra}, tolls and tip extra."


def city_note( city: CityRate ) -> str:
    word = { "official": "Official" , "derived": "Official (derived)" , "press": "Reported" }.get( city.confidence , "Official" )
    return f"{word} {city.name} meter rate."


def taxi_price( mode: str , meters: float , seconds: float , origin: tuple[ float , float ] , destination: tuple[ float , float ] ,
                code: str , overrides: dict[ str , Any ] | None = None ) -> tuple[ Cost | None , str ]:
    """The cost of a ride and, for a taxi, where the price came from. A taxi is
    priced from, in order: the person's own taxi fare for the country, an
    official flat fare matching both ends, the city's meter rate, the country
    rate. Every other mode uses estimate() as before."""
    if mode != "taxi":
        return estimate( mode , meters , seconds , code , overrides ) , ""
    if overrides and ( overrides.get( "rates" ) or {} ).get( "taxi" ):
        return estimate( mode , meters , seconds , code , overrides ) , "Your own taxi fare."
    flat = flat_fare( origin , destination )
    if flat:
        return flat_cost( flat ) , flat_note( flat )
    city = city_at( origin[ 0 ] , origin[ 1 ] )
    if city and haversine_m( destination , ( city.lat , city.lon ) ) <= city.radius_km * 1000 * TRIP_REACH:
        return city_cost( city , meters , seconds ) , city_note( city )
    return estimate( mode , meters , seconds , code , overrides ) , ""
