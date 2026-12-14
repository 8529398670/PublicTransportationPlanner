"""The paid-fares log, its summary and its regression, through the real routes."""
from __future__ import annotations

import unittest
from typing import Any
from unittest import mock

from app.tests.route_support import RoutesTestCase


class PaidFaresTest( RoutesTestCase ):
    def post( self , cookie: str , path: str , **body: Any ) -> tuple[ int , Any ]:
        return self.call( "POST" , path , cookie=cookie , body={ **body , "csrf_token": self.csrf( cookie ) } )

    def add( self , cookie: str | None = None , **fields: Any ) -> dict[ str , Any ]:
        body = { "mode": "taxi" , "amount": 100 , "country": "TH" , "currency": "THB" , "paid_on": "2026-01-10" } | fields
        status , made = self.post( cookie or self.user_cookie , "/api/paid-fares" , **body )
        self.assertEqual( status , 200 , made )
        return made

    def test_add_list_filter_and_update( self ) -> None:
        first = self.add( origin="Airport" , destination="Hotel" , meters=20000 , minutes=40 , cash=True , paid_on="2026-01-05" )
        self.add( mode="tuk_tuk" , amount=60 , notes="haggled" , paid_on="2026-02-01" )
        self.add( country="VN" , currency="VND" , amount=90000 , paid_on="2026-03-01" )
        self.assertEqual( ( first[ "cash" ] , first[ "meters" ] , first[ "minutes" ] ) , ( True , 20000 , 40 ) )

        status , listed = self.call( "GET" , "/api/paid-fares" , cookie=self.user_cookie )
        self.assertEqual( ( status , listed[ "total" ] ) , ( 200 , 3 ) )
        self.assertEqual( [ row[ "paid_on" ] for row in listed[ "paid_fares" ] ] , [ "2026-03-01" , "2026-02-01" , "2026-01-05" ] )
        get = lambda query: self.call( "GET" , "/api/paid-fares?" + query , cookie=self.user_cookie )[ 1 ][ "total" ]
        self.assertEqual( ( get( "country=th" ) , get( "mode=tuk_tuk" ) , get( "q=HAGGLED" ) , get( "q=hotel" ) , get( "country=TH&mode=taxi" ) ) , ( 2 , 1 , 1 , 1 , 1 ) )
        self.assertEqual( self.call( "GET" , "/api/paid-fares?sort=amount&dir=desc" , cookie=self.user_cookie )[ 1 ][ "paid_fares" ][ 0 ][ "amount" ] , 90000 )

        status , changed = self.post( self.user_cookie , f"/api/paid-fares/{first[ 'id' ]}/update" , amount=250.5 , notes="late night" , country="" )
        self.assertEqual( ( status , changed[ "amount" ] , changed[ "notes" ] , changed[ "country" ] , changed[ "origin" ] ) , ( 200 , 250.5 , "late night" , "" , "Airport" ) )
        self.assertEqual( self.post( self.user_cookie , f"/api/paid-fares/{first[ 'id' ]}/update" , paid_on="2026-13-45" )[ 0 ] , 400 )
        self.assertEqual( self.post( self.user_cookie , "/api/paid-fares" , mode="spaceship" , amount=1 )[ 0 ] , 400 )
        self.assertEqual( self.post( self.user_cookie , "/api/paid-fares" , mode="taxi" , amount=-1 )[ 0 ] , 400 )
        self.assertEqual( self.post( self.user_cookie , "/api/paid-fares" , mode="taxi" , amount=1 , paid_on="2026-02-30" )[ 0 ] , 400 )

    def test_delete_and_restore( self ) -> None:
        fare = self.add()
        path = f"/api/paid-fares/{fare[ 'id' ]}"
        self.assertEqual( self.post( self.user_cookie , path + "/delete" )[ 0 ] , 200 )
        self.assertEqual( self.call( "GET" , "/api/paid-fares" , cookie=self.user_cookie )[ 1 ][ "total" ] , 0 )
        self.assertEqual( self.post( self.user_cookie , path + "/delete" )[ 0 ] , 404 )
        self.assertEqual( self.post( self.user_cookie , path + "/update" , amount=1 )[ 0 ] , 404 )
        self.assertEqual( self.post( self.user_cookie , path + "/restore" )[ 0 ] , 200 )
        self.assertEqual( self.call( "GET" , "/api/paid-fares" , cookie=self.user_cookie )[ 1 ][ "total" ] , 1 )

    def test_another_user_cannot_see_or_change_mine( self ) -> None:
        fare = self.add()
        path = f"/api/paid-fares/{fare[ 'id' ]}"
        self.assertEqual( self.call( "GET" , "/api/paid-fares" , cookie=self.admin_cookie )[ 1 ][ "total" ] , 0 )
        self.assertEqual( self.call( "GET" , "/api/paid-fares/summary" , cookie=self.admin_cookie )[ 1 ][ "summaries" ] , [] )
        self.assertEqual( self.post( self.admin_cookie , path + "/update" , amount=1 )[ 0 ] , 404 )
        self.assertEqual( self.post( self.admin_cookie , path + "/delete" )[ 0 ] , 404 )
        self.assertEqual( self.post( self.admin_cookie , path + "/restore" )[ 0 ] , 404 )
        self.assertEqual( self.call( "GET" , "/api/paid-fares" , cookie=self.user_cookie )[ 1 ][ "paid_fares" ][ 0 ][ "amount" ] , 100 )

    def test_currency_and_country_defaults( self ) -> None:
        self.assertEqual( self.add( currency="" )[ "currency" ] , "THB" )
        blank = self.post( self.user_cookie , "/api/paid-fares" , mode="taxi" , amount=5 )[ 1 ]
        self.assertEqual( ( blank[ "country" ] , blank[ "currency" ] ) , ( "" , "USD" ) )
        self.assertRegex( blank[ "paid_on" ] , r"^\d{4}-\d{2}-\d{2}$" )
        with mock.patch( "app.routes.paid_fares.country_at" , return_value="VN" ) as found:
            located = self.post( self.user_cookie , "/api/paid-fares" , mode="taxi" , amount=5 , lat=10.8 , lon=106.7 )[ 1 ]
            given = self.post( self.user_cookie , "/api/paid-fares" , mode="taxi" , amount=5 , country="th" , lat=10.8 , lon=106.7 )[ 1 ]
        self.assertEqual( ( located[ "country" ] , located[ "currency" ] , given[ "country" ] , found.call_count ) , ( "VN" , "VND" , "TH" , 1 ) )

    def test_summary_and_regression( self ) -> None:
        # 3 + 2 per km exactly: 5, 7, 9, 13 for 1, 2, 3, 5 km; one short ride and one with minutes.
        for km , amount in ( ( 1 , 5 ) , ( 2 , 7 ) , ( 3 , 9 ) , ( 5 , 13 ) ):
            self.add( amount=amount , meters=km * 1000 , paid_on=f"2026-01-{km:02d}" )
        self.add( amount=40 , minutes=20 , meters=100 , paid_on="2026-01-09" )
        self.add( mode="tuk_tuk" , amount=30 , meters=1000 , paid_on="2026-01-02" )
        self.add( mode="tuk_tuk" , amount=50 , meters=1000 , paid_on="2026-01-03" )
        self.add( country="VN" , currency="VND" , amount=100000 )

        status , data = self.call( "GET" , "/api/paid-fares/summary?country=th" , cookie=self.user_cookie )
        self.assertEqual( status , 200 )
        by_mode = { row[ "mode" ]: row for row in data[ "summaries" ] }
        self.assertEqual( sorted( by_mode ) , [ "taxi" , "tuk_tuk" ] )
        taxi = by_mode[ "taxi" ]
        self.assertEqual( ( taxi[ "count" ] , taxi[ "median_amount" ] , taxi[ "distance_count" ] ) , ( 5 , 9 , 4 ) )
        self.assertEqual( ( taxi[ "median_per_km" ] , taxi[ "median_per_min" ] ) , ( 3.25 , 2.0 ) )
        self.assertEqual( ( taxi[ "first_paid_on" ] , taxi[ "last_paid_on" ] ) , ( "2026-01-01" , "2026-01-09" ) )
        self.assertEqual( taxi[ "rate" ] , { "base": 3.0 , "per_km": 2.0 , "per_min": 0.0 , "minimum": 5.0 } )
        self.assertEqual( [ point[ "paid_on" ] for point in taxi[ "history" ] ] , sorted( point[ "paid_on" ] for point in taxi[ "history" ] ) )
        self.assertEqual( taxi[ "history" ][ 0 ] , { "paid_on": "2026-01-01" , "amount": 5 , "per_km": 5.0 } )
        self.assertIsNone( taxi[ "history" ][ -1 ][ "per_km" ] )
        # Two with a distance: no fit, no base, the median per km (30 and 50 per km -> 40).
        self.assertEqual( by_mode[ "tuk_tuk" ][ "rate" ] , { "base": 0.0 , "per_km": 40.0 , "per_min": 0.0 , "minimum": 30.0 } )

        everywhere = self.call( "GET" , "/api/paid-fares/summary" , cookie=self.user_cookie )[ 1 ]
        self.assertEqual( sorted( ( row[ "mode" ] , row[ "currency" ] ) for row in everywhere[ "summaries" ] ) , [ ( "taxi" , "THB" ) , ( "taxi" , "VND" ) , ( "tuk_tuk" , "THB" ) ] )

    def test_a_negative_base_falls_back_to_median_per_km( self ) -> None:
        # 1 km costs 10, 5 km costs 50, 3 km costs 20: the line wants a negative base.
        for km , amount in ( ( 1 , 10 ) , ( 5 , 50 ) , ( 3 , 20 ) ):
            self.add( amount=amount , meters=km * 1000 )
        rate = self.call( "GET" , "/api/paid-fares/summary?country=TH" , cookie=self.user_cookie )[ 1 ][ "summaries" ][ 0 ][ "rate" ]
        self.assertEqual( ( rate[ "base" ] , rate[ "per_km" ] , rate[ "minimum" ] ) , ( 0.0 , 10.0 , 10.0 ) )


if __name__ == "__main__":
    unittest.main()
