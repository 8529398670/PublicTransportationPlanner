"""Rough fares for the rides no API prices: taxis, rideshare, tuk-tuks,
moto-taxis, shared taxis, rental cars, flights.

These are starting guesses in the local currency, always shown as estimates.
The Fares screen lets the owner (for everyone) and each person (for
themselves) replace any of them; app/models/fares.py keeps those, and
estimate() takes the overrides first.

A country not listed falls back to a price tier in US dollars.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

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
