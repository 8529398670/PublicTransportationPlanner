"""Moving an account of this app to another instance (account_move, and the
export / import routes' parts): the planner's own parts. Saved trips, paid
fares and observations use register_user_data_records; fares (a setting) and
watches (not copied, one per saved trip) have hooks of their own."""
from __future__ import annotations

import io
import json
import tarfile
from typing import Any

from app.core import config , db
from app.models import fares , transfer , trips , user_data , users
from app.models import watches as watch_model
from app.tests.route_support import RoutesTestCase

RATES = { "taxi": { "base": 35 , "per_km": 8 , "per_min": 1 , "minimum": 60 } }


def pack( part: str , lines: list[ dict[ str , Any ] ] ) -> bytes:
    """A bundle of one part, its lines as given."""
    manifest = {
        "format": 1 , "app": config.APP_SLUG , "exported_at": "2026-12-14T12:00:00Z" ,
        "account": { "id": 7 , "display_name": "Alice" , "role": "user" , "expires_at": None } ,
        "parts": [ { "name": part , "records": len( lines ) } ] , "not_transferred": [] ,
    }
    buffer = io.BytesIO()
    with tarfile.open( fileobj=buffer , mode="w:gz" , format=tarfile.PAX_FORMAT ) as tar:
        for name , data in [ ( "manifest.json" , json.dumps( manifest ).encode() ) , ( f"parts/{part}.jsonl" , "".join( json.dumps( line ) + "\n" for line in lines ).encode() ) ]:
            info = tarfile.TarInfo( name )
            info.mode , info.size = 0o600 , len( data )
            tar.addfile( info , io.BytesIO( data ) )
    return buffer.getvalue()


class PlannerTransfer( RoutesTestCase ):
    def setUp( self ) -> None:
        super().setUp()
        self.alice = users.create_user( self.store , "Alice" , users.ROLE_USER )
        other , self.target , _ = self.second_instance( "Target" )
        self.target_iid = other.iid
        self.there = users.create_user( self.target , "Alice there" , users.ROLE_USER )
        self.kept = self.trip( "Kept" )
        self.gone = self.trip( "Gone" )
        self.assertTrue( trips.delete_trip( self.store , self.gone.id , self.alice.id ) )
        watch_model.set_watch( self.store , self.alice.id , self.kept.id , True , 12 )
        watch_model.set_watch( self.store , self.alice.id , self.gone.id , True , 12 )
        fares.set_override( self.store , self.alice.id , "th" , "thb" , RATES )
        fares.set_override( self.store , None , "TH" , "THB" , RATES )

    def trip( self , name: str , store: Any = None , user_id: int = 0 ) -> trips.Trip:
        ask = { "points": [ { "lat": 39.99 , "lon": -82.88 , "name": "Columbus" } , { "lat": 41.78 , "lon": -87.75 , "name": "Chicago" } ] , "when": "2027-01-01T10:00:00Z" }
        return trips.create_trip( store or self.store , user_id or self.alice.id , name , ask , {} )

    def move( self , ** body: Any ) -> tuple[ int , Any ]:
        path = f"/api/owner/instances/{self.iid}/users/{self.alice.id}/move"
        body = { "to_iid": self.target_iid , ** body }
        return self.call( "POST" , path , cookie=self.control_cookie , body={ ** body , "csrf_token": self.csrf( self.control_cookie ) } )

    def bundle( self , user_id: int ) -> bytes:
        chunks: list[ bytes ] = []
        transfer.export_user_data( self.store , user_id , None , chunks.append )
        return b"".join( chunks )

    def import_( self , data: bytes , store: Any = None , user_id: int = 0 , dry_run: bool = False , clash: str = "suffix" ) -> transfer.ImportReport:
        options = transfer.ImportOptions( on_name_clash=clash , dry_run=dry_run )
        return transfer.import_user_data( store or self.target , user_id or self.there.id , None , io.BytesIO( data ) , options , 1 << 30 )

    def part( self , report: transfer.ImportReport , name: str ) -> user_data.PartReport:
        return next( each for each in report.parts if each.name == name )

    def test_the_parts_move_and_nothing_is_left_behind_by_name( self ) -> None:
        names = { part.name: part for part in user_data.all_parts() }
        for name in ( "trips" , "paid_fares" , "observations" , "fares" , "watches" ):
            self.assertTrue( names[ name ].transferable() , name )
            self.assertEqual( names[ name ].not_transferred() , "" , name )
        # Trips come before the watches that point at them.
        order = [ part.name for part in user_data.all_parts() ]
        self.assertLess( order.index( "trips" ) , order.index( "watches" ) )
        # Copying still leaves watches behind, with its reason.
        self.assertTrue( names[ "watches" ].not_copied )
        self.assertIsNone( names[ "watches" ].copy )

    def test_a_move_carries_fares_and_watches_and_cleans_the_source( self ) -> None:
        status , reply = self.move( into_user_id=self.there.id )
        self.assertEqual( status , 200 , reply )
        parts = { each[ "name" ]: each for each in reply[ "parts" ] }
        self.assertEqual( parts[ "fares" ][ "imported" ] , 1 )
        # The deleted trip did not come, so its watch did not either.
        self.assertEqual( ( parts[ "watches" ][ "imported" ] , parts[ "watches" ][ "skipped" ] ) , ( 1 , 1 ) )
        self.assertEqual( [ each.name for each in trips.list_trips( self.target , self.there.id ) ] , [ "Kept" ] )
        [ trip ] = trips.list_trips( self.target , self.there.id )
        [ watch ] = watch_model.list_watches( self.target , self.there.id )
        self.assertEqual( ( watch.trip_id , watch.enabled , watch.every_hours ) , ( trip.id , True , 12 ) )
        self.assertNotEqual( trip.id , self.kept.id )
        self.assertIsNotNone( watch.next_run )
        own = fares.list_overrides( self.target , self.there.id )
        self.assertEqual( [ ( each[ "country" ] , each[ "currency" ] , each[ "rates" ][ "taxi" ][ "base" ] ) for each in own ] , [ ( "TH" , "THB" , 35 ) ] )
        # The shared fares of the source instance did not come along.
        self.assertEqual( fares.list_overrides( self.target , None ) , [] )
        # Gone from the source: the account, its own fares, its watches.
        self.assertIsNone( users.get_user( self.store , self.alice.id ) )
        self.assertIsNone( self.store.get( db.BUCKET_FARE_OVERRIDES , fares.key_for( self.alice.id ) ) )
        self.assertEqual( watch_model.list_watches( self.store ) , [] )
        # The shared fares stay at the source.
        self.assertEqual( len( fares.list_overrides( self.store , None ) ) , 1 )

    def test_a_fare_the_target_has_is_a_clash_and_is_kept( self ) -> None:
        fares.set_override( self.target , self.there.id , "TH" , "USD" , { "taxi": { "base": 1 } } )
        report = self.import_( self.bundle( self.alice.id ) )
        done = self.part( report , "fares" )
        self.assertEqual( ( done.copied , done.skipped , done.clashes ) , ( 0 , 1 , [ "TH" ] ) )
        [ kept ] = fares.list_overrides( self.target , self.there.id )
        self.assertEqual( kept[ "currency" ] , "USD" )

    def test_a_watch_whose_trip_was_skipped_as_a_clash_is_skipped( self ) -> None:
        self.trip( "Kept" , self.target , self.there.id )
        report = self.import_( self.bundle( self.alice.id ) , clash="skip" )
        self.assertEqual( self.part( report , "trips" ).skipped , 1 )
        self.assertEqual( self.part( report , "watches" ).copied , 0 )
        self.assertEqual( watch_model.list_watches( self.target , self.there.id ) , [] )

    def test_a_dry_run_writes_nothing( self ) -> None:
        report = self.import_( self.bundle( self.alice.id ) , dry_run=True )
        self.assertEqual( self.part( report , "watches" ).copied , 1 )
        self.assertEqual( watch_model.list_watches( self.target ) , [] )
        self.assertEqual( fares.list_overrides( self.target , self.there.id ) , [] )

    def test_watches_over_the_limit_arrive_switched_off( self ) -> None:
        for number in range( watch_model.WATCHES_MAX ):
            mine = self.trip( f"Mine {number}" , self.target , self.there.id )
            watch_model.set_watch( self.target , self.there.id , mine.id , True )
        self.import_( self.bundle( self.alice.id ) )
        found = [ watch for watch in watch_model.list_watches( self.target , self.there.id ) if watch.trip_id not in { each.id for each in trips.list_trips( self.target , self.there.id ) if each.name.startswith( "Mine" ) } ]
        self.assertEqual( [ ( watch.enabled , watch.next_run ) for watch in found ] , [ ( False , None ) ] )

    def test_a_malformed_record_is_a_bad_bundle( self ) -> None:
        for part , lines in [
            ( "fares" , [ { "country": "THAILAND" , "currency": "THB" , "rates": RATES } ] ) ,
            ( "fares" , [ { "country": "TH" , "currency": "THB" , "rates": { "spaceship": {} } } ] ) ,
            ( "fares" , [ { "country": "TH" , "currency": "THB" , "rates": "none" } ] ) ,
            ( "watches" , [ { "trip_id": 5 , "enabled": True , "every_hours": 12 } ] ) ,
            ( "watches" , [ { "trip_id": "x" , "enabled": True , "every_hours": 1 } ] ) ,
            ( "watches" , [ { "trip_id": "x" , "enabled": True , "every_hours": 12 , "last_run": "soon" } ] ) ,
        ]:
            data = pack( part , lines )
            with self.assertRaises( transfer.BadBundleError , msg=f"{part} {lines}" ):
                self.import_( data )
        self.assertEqual( fares.list_overrides( self.target , self.there.id ) , [] )
