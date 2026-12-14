"""Saved trips and fare overrides, through the real routes."""
from __future__ import annotations

import unittest
from typing import Any

from app.models import fares as fare_model
from app.tests.route_support import RoutesTestCase

PLACE = { "name": "Here" , "lat": 13.75 , "lon": 100.5 }
ASK = { "points": [ PLACE , { "name": "There" , "lat": 14.0 , "lon": 100.7 } ] , "modes": [ "taxi" ] }
ITINERARY = {
    "legs": [ { "mode": "taxi" , "family": "hail" , "origin": PLACE , "destination": { "name": "There" , "lat": 14.0 , "lon": 100.7 } , "seconds": 1800 } ] ,
    "seconds": 1800 , "waiting_seconds": 0 , "transfers": 0 , "walk_seconds": 0 , "hail_seconds": 1800 , "uncertain_seconds": 0 ,
    "costs": { "THB": 250.0 } , "cash": True , "start": "2026-01-01T00:00:00+00:00" , "end": "2026-01-01T00:30:00+00:00" ,
    "sources": [ "road" ] , "warnings": [] ,
}


class TripsAndFaresTest( RoutesTestCase ):
    def post( self , cookie: str , path: str , **body: Any ) -> tuple[ int , Any ]:
        return self.call( "POST" , path , cookie=cookie , body={ **body , "csrf_token": self.csrf( cookie ) } )

    def test_trips_are_private_and_undoable( self ) -> None:
        mine , theirs = self.user_cookie , self.admin_cookie
        status , trip = self.post( mine , "/api/trips" , name="  Home to work " , ask=ASK , itinerary=ITINERARY )
        self.assertEqual( ( status , trip[ "name" ] , trip[ "from_name" ] , trip[ "to_name" ] ) , ( 200 , "Home to work" , "Here" , "There" ) )
        path = f"/api/trips/{trip[ 'id' ]}"
        status , listed = self.call( "GET" , "/api/trips" , cookie=mine )
        self.assertEqual( ( status , listed[ "total" ] ) , ( 200 , 1 ) )
        self.assertEqual( self.call( "GET" , "/api/trips" , cookie=theirs )[ 1 ][ "total" ] , 0 )
        self.assertEqual( self.call( "GET" , path , cookie=theirs )[ 0 ] , 404 )
        self.assertEqual( self.post( theirs , path + "/delete" )[ 0 ] , 404 )

        status , renamed = self.post( mine , path + "/update" , name="Commute" , notes="by taxi" , expect="Home to work" )
        self.assertEqual( ( status , renamed[ "name" ] , renamed[ "notes" ] ) , ( 200 , "Commute" , "by taxi" ) )
        self.assertEqual( self.post( mine , path + "/update" , name="x" , expect="stale" )[ 0 ] , 409 )

        self.assertEqual( self.post( mine , path + "/delete" )[ 0 ] , 200 )
        self.assertEqual( self.call( "GET" , "/api/trips" , cookie=mine )[ 1 ][ "total" ] , 0 )
        self.assertEqual( self.post( mine , path + "/restore" )[ 0 ] , 200 )
        self.assertEqual( self.call( "GET" , path , cookie=mine )[ 1 ][ "itinerary" ][ "costs" ] , { "THB": 250.0 } )

    def test_a_trip_needs_a_name_and_a_size_under_the_cap( self ) -> None:
        self.assertEqual( self.post( self.user_cookie , "/api/trips" , name="   " , ask=ASK , itinerary=ITINERARY )[ 0 ] , 400 )
        big = dict( ITINERARY , warnings=[ "x" * 1000 ] * 600 )
        self.assertEqual( self.post( self.user_cookie , "/api/trips" , name="big" , ask=ASK , itinerary=big )[ 0 ] , 413 )

    def test_fares_merge_mine_over_shared_over_defaults( self ) -> None:
        rates = lambda base: { "taxi": { "base": base , "per_km": 1 , "per_min": 0 , "minimum": 0 } }
        self.assertEqual( self.post( self.user_cookie , "/api/admin/fares/th/set" , currency="THB" , rates=rates( 1 ) )[ 0 ] , 403 )
        status , shared = self.post( self.admin_cookie , "/api/admin/fares/th/set" , currency="thb" , rates={ **rates( 40 ) , "tuk_tuk": { "base": 20 } } )
        self.assertEqual( ( status , shared[ "country" ] , shared[ "currency" ] ) , ( 200 , "TH" , "THB" ) )
        self.assertEqual( self.post( self.user_cookie , "/api/fares/TH/set" , currency="THB" , rates=rates( 55 ) )[ 0 ] , 200 )

        self.assertEqual( self.post( self.user_cookie , "/api/fares/TH/set" , currency="THB" , rates={ "spaceship": { "base": 1 } } )[ 0 ] , 400 )
        self.assertEqual( self.post( self.user_cookie , "/api/fares/TH/set" , currency="THB" , rates={ "taxi": { "base": -1 } } )[ 0 ] , 400 )

        status , defaults = self.call( "GET" , "/api/fares/defaults?country=th" , cookie=self.user_cookie )
        self.assertEqual( ( status , defaults[ "country" ] , defaults[ "known" ] , defaults[ "mine" ][ "rates" ][ "taxi" ][ "base" ] ) , ( 200 , "TH" , True , 55 ) )
        self.assertEqual( defaults[ "shared" ][ "rates" ][ "taxi" ][ "base" ] , 40 )

        merged = fare_model.merged( { "TH": { "currency": "THB" , "rates": { "taxi": { "base": 40 } , "tuk_tuk": { "base": 20 } } } } ,
                                    { "TH": { "currency": "THB" , "rates": { "taxi": { "base": 55 } } } } )
        self.assertEqual( merged[ "TH" ][ "rates" ] , { "taxi": { "base": 55 } , "tuk_tuk": { "base": 20 } } )

        self.assertEqual( self.post( self.user_cookie , "/api/fares/TH/delete" )[ 0 ] , 200 )
        self.assertEqual( self.post( self.user_cookie , "/api/fares/TH/delete" )[ 0 ] , 404 )
        self.assertEqual( self.call( "GET" , "/api/admin/fares" , cookie=self.user_cookie )[ 0 ] , 403 )
        self.assertEqual( self.call( "GET" , "/api/admin/fares" , cookie=self.admin_cookie )[ 1 ][ "total" ] , 1 )


if __name__ == "__main__":
    unittest.main()
