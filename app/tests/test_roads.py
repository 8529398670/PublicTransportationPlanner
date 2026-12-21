"""The road engines: the shared-key file shapes, the usable engines, drive(),
and a key sealed on a user record (app/roads, app/models/provider_keys.py)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.core import db , encryption
from app.models import provider_keys
from app.roads import access as roads_access
from app.roads.providers import ENGINES , Candidate , ProviderError , ors

KEY_ONE = "abcd1234efgh5678"
KEY_TWO = "zyxw9876vuts5432"


def access( keys: dict[ str , str ] | None = None , urls: dict[ str , str ] | None = None ) -> roads_access.Access:
    base = { "valhalla": "https://valhalla.example" , "osrm": "https://osrm.example" , "ors": "https://ors.example" , "graphhopper": "https://graphhopper.com/api/1" }
    base.update( urls or {} )
    return roads_access.Access( keys=keys or {} , urls=base , timeout=5.0 )


class ParseImport( unittest.TestCase ):
    def test_a_plain_object( self ) -> None:
        keys , bad , unknown = provider_keys.parse_import( { "ors": KEY_ONE , "osrm": "ignored-free-engine" , "mapbox": "short" } )
        self.assertEqual( keys , { "ors": KEY_ONE } )
        self.assertEqual( bad , [ "mapbox" ] )
        self.assertEqual( unknown , [ "osrm" ] )

    def test_an_account_export_prefers_the_shared_keys( self ) -> None:
        export = { "format": "x" , "api_keys": { "ors": KEY_ONE , "google": KEY_ONE } , "shared_api_keys": { "ors": KEY_TWO } }
        keys , bad , unknown = provider_keys.parse_import( export )
        self.assertEqual( keys , { "ors": KEY_TWO , "google": KEY_ONE } )
        self.assertEqual( ( bad , unknown ) , ( [] , [] ) )

    def test_not_an_object( self ) -> None:
        with self.assertRaises( ValueError ):
            provider_keys.parse_import( [ 1 ] )


class Usable( unittest.TestCase ):
    def test_free_engines_come_first( self ) -> None:
        ready = access( { "ors": KEY_ONE , "google": KEY_ONE } ).usable_ids()
        self.assertEqual( ready[ :2 ] , [ "valhalla" , "osrm" ] )
        self.assertEqual( set( ready ) , { "valhalla" , "osrm" , "ors" , "google" } )

    def test_an_empty_address_switches_an_engine_off( self ) -> None:
        self.assertNotIn( "osrm" , access( urls={ "osrm": "" } ).usable_ids() )

    def test_the_keys_are_not_in_the_repr( self ) -> None:
        self.assertNotIn( KEY_ONE , repr( access( { "ors": KEY_ONE } ) ) )


class Drive( unittest.TestCase ):
    POINTS = [ ( 39.96 , -82.99 ) , ( 40.29 , -83.06 ) ]

    def fake( self , answers: dict[ str , object ] ):
        def cached_fetch( engine , points , ask , key , url , timeout ):
            answer = answers[ engine.id ]
            if isinstance( answer , Exception ):
                raise answer
            return answer

        return mock.patch.object( roads_access , "cached_fetch" , cached_fetch )

    def test_the_first_engine_that_answers_wins( self ) -> None:
        good = Candidate( coords=self.POINTS , seconds=1200 , meters=40000 )
        with self.fake( { "valhalla": ProviderError( "down" ) , "osrm": [ good ] } ):
            found = roads_access.drive( access() , self.POINTS )
        self.assertEqual( found , ( "osrm" , good ) )

    def test_openrouteservice_is_asked_for_geojson( self ) -> None:
        feature = { "geometry": { "coordinates": [ [ -82.99 , 39.96 ] , [ -83.06 , 40.29 ] ] } , "properties": { "summary": { "duration": 1200 , "distance": 40000 } } }
        with mock.patch.object( ors , "request_json" , return_value={ "features": [ feature ] } ) as asked:
            ors.fetch( self.POINTS , False , KEY_ONE , "https://ors.example" , 5.0 )
        self.assertEqual( asked.call_args.kwargs[ "headers" ][ "Accept" ] , "application/geo+json" )

    def test_nothing_usable_or_nothing_answering_is_none( self ) -> None:
        self.assertIsNone( roads_access.drive( access( urls={ "valhalla": "" , "osrm": "" , "ors": "" , "graphhopper": "" } ) , self.POINTS ) )
        with self.fake( { "valhalla": ProviderError( "x" ) , "osrm": ProviderError( "y" ) } ):
            self.assertIsNone( roads_access.drive( access( urls={ "ors": "" , "graphhopper": "" } ) , self.POINTS ) )
        self.assertIsNone( roads_access.drive( access() , self.POINTS[ :1 ] ) )

    def test_engine_ids_narrow_the_ask( self ) -> None:
        good = Candidate( coords=self.POINTS , seconds=60 , meters=900 )
        with self.fake( { "osrm": [ good ] } ):
            self.assertEqual( roads_access.drive( access() , self.POINTS , [ "osrm" ] ) , ( "osrm" , good ) )


class UserKeys( unittest.TestCase ):
    def test_a_user_key_is_sealed_in_the_record( self ) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup( directory.cleanup )
        store = db.open_store( Path( directory.name ) / "app.db" , encryption.generate_key_hex() , True )
        store.put( db.BUCKET_USERS , 1 , { "name": "owner" } )
        self.assertTrue( provider_keys.set_user_key( store , 1 , "ors" , KEY_ONE ) )
        self.assertNotIn( KEY_ONE , store.get( db.BUCKET_USERS , 1 )[ provider_keys.FIELD_PREFIX + "ors" ] )
        self.assertEqual( provider_keys.get_user_keys( store , 1 ) , { "ors": KEY_ONE } )
        self.assertEqual( provider_keys.hint( KEY_ONE ) , "…" + KEY_ONE[ -4: ] )
        self.assertTrue( provider_keys.delete_user_key( store , 1 , "ors" ) )
        self.assertEqual( provider_keys.get_user_keys( store , 1 ) , {} )

    def test_every_keyed_engine_has_a_config_field( self ) -> None:
        from dataclasses import fields

        from app.core.config import ProviderKeysSection

        self.assertEqual( { item.name for item in fields( ProviderKeysSection ) } , { engine_id for engine_id , engine in ENGINES.items() if engine.needs_key } )


if __name__ == "__main__":
    unittest.main()
