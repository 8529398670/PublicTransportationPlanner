"""Fare overrides: replacements for the default ride fare tables in
app/journey/fares.py, set by an admin for everyone in the instance ("shared")
or by a person for themselves. A person's own wins over the shared one, per
country and per mode.

Each scope (shared, or one person) is one record holding all its countries,
so planning, which reads these on every request, costs two reads however many
countries are set:

    key "shared" or "user:<id>" -> {
        id, user_id (null for shared), updated_at,
        countries: { "TH": { currency, rates: { mode: { base, per_km, per_min, minimum } } , updated_at } }
    }

Changing a country goes through one write transaction, so two edits to
different countries never lose each other.
"""
from __future__ import annotations

import copy
import math
from typing import Any

from app.core.db import BUCKET_FARE_OVERRIDES , Record , Store , Transaction
from app.models import to_iso , utc_now
from app.models.transfer import BadBundleError
from app.models.user_data import PartReport , register_user_data
from app.models.users import User

# The modes a fare can be set for: the ones app/journey/fares prices by rate.
MODES = ( "taxi" , "rideshare" , "tuk_tuk" , "moto_taxi" , "shared_taxi" , "rental_car" , "other" , "boat" , "scooter" )
FIELDS = ( "base" , "per_km" , "per_min" , "minimum" )
SHARED_KEY = "shared"
# Countries one scope may override; there are fewer than 250 on earth.
COUNTRIES_MAX = 260
AMOUNT_MAX = 1e9


class BadFareError( ValueError ):
    """A country, currency or rate that cannot be stored."""


class FareLimitError( Exception ):
    def __init__( self ) -> None:
        super().__init__( f"at most {COUNTRIES_MAX} countries can have their own fares" )


def key_for( user_id: int | None ) -> str:
    return SHARED_KEY if user_id is None else f"user:{user_id}"


def clean_country( code: str ) -> str:
    cleaned = code.strip().upper()
    if len( cleaned ) != 2 or not cleaned.isascii() or not cleaned.isalpha():
        raise BadFareError( "a country is a 2-letter ISO 3166 code" )
    return cleaned


def clean_currency( currency: str ) -> str:
    cleaned = currency.strip().upper()
    if len( cleaned ) != 3 or not cleaned.isascii() or not cleaned.isalpha():
        raise BadFareError( "a currency is a 3-letter code" )
    return cleaned


def clean_rates( rates: dict[ str , dict[ str , float ] ] ) -> dict[ str , dict[ str , float ] ]:
    """Checks every mode and number, and answers the rates with all four
    fields present."""
    cleaned: dict[ str , dict[ str , float ] ] = {}
    for mode , rate in rates.items():
        if mode not in MODES:
            raise BadFareError( f"{mode} is not a mode with a fare" )
        row: dict[ str , float ] = {}
        for field in FIELDS:
            value = float( rate.get( field , 0.0 ) )
            if not math.isfinite( value ) or value < 0 or value > AMOUNT_MAX:
                raise BadFareError( f"{field} must be between 0 and {AMOUNT_MAX:g}" )
            row[ field ] = value
        cleaned[ mode ] = row
    return cleaned


def _countries( record: Record | None ) -> dict[ str , Any ]:
    return {} if record is None else record.get( "countries" ) or {}


def list_overrides( store: Store , user_id: int | None ) -> list[ dict[ str , Any ] ]:
    """One scope's countries, by code: { country, currency, rates, updated_at }."""
    found = _countries( store.get( BUCKET_FARE_OVERRIDES , key_for( user_id ) ) )
    return [ { "country": code , **found[ code ] } for code in sorted( found ) ]


def get_override( store: Store , user_id: int | None , country: str ) -> dict[ str , Any ] | None:
    found = _countries( store.get( BUCKET_FARE_OVERRIDES , key_for( user_id ) ) ).get( country )
    return None if found is None else { "country": country , **found }


def set_override( store: Store , user_id: int | None , country: str , currency: str , rates: dict[ str , dict[ str , float ] ] ) -> dict[ str , Any ]:
    """Replaces a scope's override for one country. Raises BadFareError or
    FareLimitError."""
    code , money , table = clean_country( country ) , clean_currency( currency ) , clean_rates( rates )
    key = key_for( user_id )
    now = to_iso( utc_now() )
    entry = { "currency": money , "rates": table , "updated_at": now }
    with store.transaction() as transaction:
        record = transaction.get( BUCKET_FARE_OVERRIDES , key ) or { "id": key , "user_id": user_id , "countries": {} }
        record.setdefault( "countries" , {} )
        if code not in record[ "countries" ] and len( record[ "countries" ] ) >= COUNTRIES_MAX:
            raise FareLimitError()
        record[ "countries" ][ code ] = entry
        record[ "updated_at" ] = now
        transaction.put( BUCKET_FARE_OVERRIDES , key , record )
    return { "country": code , **entry }


def delete_override( store: Store , user_id: int | None , country: str ) -> bool:
    """Back to the defaults for one country. False when there was no override."""
    code = clean_country( country )
    removed = False

    def mutate( record: Record ) -> None:
        nonlocal removed
        removed = record.get( "countries" , {} ).pop( code , None ) is not None
        record[ "updated_at" ] = to_iso( utc_now() )

    return store.update_value( BUCKET_FARE_OVERRIDES , key_for( user_id ) , mutate ) is not None and removed


def merged( shared: dict[ str , Any ] , own: dict[ str , Any ] ) -> dict[ str , dict[ str , Any ] ]:
    """Country code -> { currency, rates }: the person's own rates over the
    shared ones per mode, and their currency when they have set the country."""
    result: dict[ str , dict[ str , Any ] ] = {}
    for code in shared.keys() | own.keys():
        base = shared.get( code ) or {}
        mine = own.get( code ) or {}
        result[ code ] = {
            "currency": mine.get( "currency" ) or base.get( "currency" ) ,
            "rates": copy.deepcopy( base.get( "rates" ) or {} ) | copy.deepcopy( mine.get( "rates" ) or {} ) ,
        }
    return result


def overrides_for( request: Any ) -> dict[ str , dict[ str , Any ] ]:
    """What the planner prices rides with for this request: the shared fares
    with the signed-in person's own on top, by country, as app/journey/fares
    .estimate takes them. Two reads, so it is cheap on every plan."""
    # Here: these modules import the models.
    from app.core.security import actor_from
    from app.routes.helpers import get_store

    store = get_store( request )
    actor = actor_from( request )
    shared = _countries( store.get( BUCKET_FARE_OVERRIDES , SHARED_KEY ) )
    own = _countries( store.get( BUCKET_FARE_OVERRIDES , key_for( actor.user.id ) ) ) if actor is not None else {}
    return merged( shared , own )


def copy_fares( tx: Transaction , from_user: User , to_user: User , ids: Any , options: Any ) -> PartReport:
    """Gives to_user from_user's own fares for the countries they have none of."""
    report = PartReport()
    source = tx.get( BUCKET_FARE_OVERRIDES , key_for( from_user.id ) )
    if source is None:
        return report
    key = key_for( to_user.id )
    target = tx.get( BUCKET_FARE_OVERRIDES , key ) or { "id": key , "user_id": to_user.id , "countries": {} , "updated_at": to_iso( utc_now() ) }
    for code , entry in _countries( source ).items():
        if code in target[ "countries" ]:
            report.skipped += 1
            report.clash( code )
        else:
            target[ "countries" ][ code ] = copy.deepcopy( entry )
            report.copied += 1
    tx.put( BUCKET_FARE_OVERRIDES , key , target )
    return report


def export_fares( tx: Transaction , user: User , out: Any ) -> None:
    """One line per country the account has its own fares for:
    { country, currency, rates, updated_at }. The shared fares stay with the
    instance."""
    found = _countries( tx.get( BUCKET_FARE_OVERRIDES , key_for( user.id ) ) )
    for code in sorted( found ):
        out.write( { "country": code , ** found[ code ] } )


def import_fares( tx: Transaction , user: User , reader: Any , ids: Any , options: Any ) -> PartReport:
    """Each line given to user for a country they have no fares of their own
    for, as copy_fares does; a country they already have is a clash and is
    skipped. Checked as set_override checks."""
    report = PartReport()
    key = key_for( user.id )
    target = tx.get( BUCKET_FARE_OVERRIDES , key ) or { "id": key , "user_id": user.id , "countries": {} , "updated_at": to_iso( utc_now() ) }
    target.setdefault( "countries" , {} )
    for line in reader:
        try:
            code , money , table = clean_country( str( line.get( "country" , "" ) ) ) , clean_currency( str( line.get( "currency" , "" ) ) ) , clean_rates( line.get( "rates" ) )
        except ( BadFareError , AttributeError , TypeError , ValueError ):
            raise BadBundleError( "fares: a line needs a country, a currency and rates" ) from None
        if code in target[ "countries" ]:
            report.skipped += 1
            report.clash( code )
            continue
        if len( target[ "countries" ] ) >= COUNTRIES_MAX:
            raise BadBundleError( f"fares: more than {COUNTRIES_MAX} countries" )
        updated = line.get( "updated_at" )
        target[ "countries" ][ code ] = { "currency": money , "rates": table , "updated_at": updated if isinstance( updated , str ) else to_iso( utc_now() ) }
        report.copied += 1
    if report.copied:
        target[ "updated_at" ] = to_iso( utc_now() )
        tx.put( BUCKET_FARE_OVERRIDES , key , target )
    return report


def left_fares( tx: Transaction , user: User ) -> None:
    """The account's own fares go with it (AUTH-89): they were its alone. The
    shared fares (user_id null) stay."""
    tx.delete( BUCKET_FARE_OVERRIDES , key_for( user.id ) )


# "Duplicate a person" copies their own fares (never the shared ones).
register_user_data(
    "fares" , copy_fares , export=export_fares , import_=import_fares , left=left_fares ,
    not_mirrored="a setting, not data: each account keeps its own" ,
)
