"""Prices you saw, watched trips, the check, and the outlook, through the real routes."""
from __future__ import annotations

import unittest
from datetime import datetime , timedelta , timezone
from typing import Any
from unittest import mock

from app.journey import compose , watching
from app.journey.model import Cost , Itinerary , Leg , Place
from app.live.types import PriceQuote , StationTime , TrainRun
from app.models import observations , trips , utc_now
from app.models import watches as watch_model
from app.tests.route_support import RoutesTestCase


def iso( moment: datetime ) -> str:
    return moment.astimezone( timezone.utc ).strftime( "%Y-%m-%dT%H:%M:%SZ" )


class WatchesTest( RoutesTestCase ):
    def post( self , cookie: str , path: str , ** body: Any ) -> tuple[ int , Any ]:
        return self.call( "POST" , path , cookie=cookie , body={ ** body , "csrf_token": self.csrf( cookie ) } )

    def seen( self , cookie: str | None = None , ** fields: Any ) -> dict[ str , Any ]:
        body = { "mode": "flight" , "origin": "cmh" , "destination": "MDW" , "amount": 120 , "currency": "usd" , "travel_date": "2026-06-11" } | fields
        status , made = self.post( cookie or self.user_cookie , "/api/observations" , ** body )
        self.assertEqual( status , 200 , made )
        return made

    def make_trip( self , when: str ) -> trips.Trip:
        ask = { "points": [ { "lat": 39.99 , "lon": -82.88 , "name": "Columbus" } , { "lat": 41.78 , "lon": -87.75 , "name": "Chicago" } ] , "when": when }
        return trips.create_trip( self.store , self.user.id , "Visit" , ask , {} )

    # --- sightings ---------------------------------------------------------

    def test_log_list_update_delete_restore( self ) -> None:
        first = self.seen( carrier="United" , number="UA 12" , fare_class="economy" , notes="at the desk" )
        self.assertEqual( ( first[ "route" ] , first[ "kind" ] , first[ "source" ] , first[ "currency" ] , first[ "value" ] ) , ( "CMH→MDW" , "price" , "seen" , "USD" , 120 ) )
        self.assertIsNotNone( first[ "days_ahead" ] )
        self.seen( mode="rail" , origin="Columbus" , destination="Chicago" , amount=40 , travel_date="" )
        status , listed = self.call( "GET" , "/api/observations?source=seen" , cookie=self.user_cookie )
        self.assertEqual( ( status , listed[ "total" ] ) , ( 200 , 2 ) )
        get = lambda query: self.call( "GET" , "/api/observations?" + query , cookie=self.user_cookie )[ 1 ][ "total" ]
        self.assertEqual( ( get( "route=cmh→mdw" ) , get( "mode=rail" ) , get( "q=desk" ) , get( "kind=delay" ) ) , ( 1 , 1 , 1 , 0 ) )

        path = f"/api/observations/{first[ 'id' ]}"
        status , changed = self.post( self.user_cookie , path + "/update" , amount=99.5 , destination="ord" , travel_date="" )
        self.assertEqual( ( status , changed[ "value" ] , changed[ "route" ] , changed[ "days_ahead" ] ) , ( 200 , 99.5 , "CMH→ORD" , None ) )
        self.assertEqual( self.post( self.user_cookie , path + "/update" , travel_date="2026-13-45" )[ 0 ] , 400 )
        self.assertEqual( self.post( self.user_cookie , "/api/observations" , mode="spaceship" , origin="a" , destination="b" , amount=1 )[ 0 ] , 400 )
        self.assertEqual( self.post( self.user_cookie , "/api/observations" , mode="flight" , origin="a" , destination="b" , amount=-1 )[ 0 ] , 400 )

        self.assertEqual( self.post( self.user_cookie , path + "/delete" )[ 0 ] , 200 )
        self.assertEqual( get( "source=seen" ) , 1 )
        self.assertEqual( self.post( self.user_cookie , path + "/delete" )[ 0 ] , 404 )
        self.assertEqual( self.post( self.user_cookie , path + "/restore" )[ 0 ] , 200 )
        self.assertEqual( get( "source=seen" ) , 2 )

    def test_another_user_cannot_see_or_change_mine( self ) -> None:
        mine = self.seen()
        path = f"/api/observations/{mine[ 'id' ]}"
        self.assertEqual( self.call( "GET" , "/api/observations" , cookie=self.admin_cookie )[ 1 ][ "total" ] , 0 )
        self.assertEqual( self.call( "GET" , "/api/observations/outlook?route=CMH→MDW" , cookie=self.admin_cookie )[ 1 ][ "count" ] , 0 )
        for action in ( "update" , "delete" , "restore" ):
            self.assertEqual( self.post( self.admin_cookie , f"{path}/{action}" )[ 0 ] , 404 , action )

    def test_a_recorded_price_is_not_a_sighting( self ) -> None:
        item = observations.build( self.user.id , "price" , "flight" , "CMH" , "MDW" , 80 , currency="USD" , source="serpapi" )
        observations.record_many( self.store , self.user.id , [ item ] )
        path = f"/api/observations/{item.id}"
        self.assertEqual( self.post( self.user_cookie , path + "/delete" )[ 0 ] , 400 )
        self.assertEqual( self.post( self.user_cookie , path + "/update" , amount=1 )[ 0 ] , 400 )

    def test_currency_from_where_you_are( self ) -> None:
        with mock.patch( "app.routes.observations.country_at" , return_value="TH" ):
            made = self.post( self.user_cookie , "/api/observations" , mode="bus" , origin="a" , destination="b" , amount=5 , lat=13.7 , lon=100.5 )[ 1 ]
        self.assertEqual( made[ "currency" ] , "THB" )
        self.assertEqual( self.post( self.user_cookie , "/api/observations" , mode="bus" , origin="a" , destination="b" , amount=5 )[ 1 ][ "currency" ] , "USD" )

    # --- watches -----------------------------------------------------------

    def test_watch_and_unwatch( self ) -> None:
        trip = self.make_trip( "" )
        status , watch = self.post( self.user_cookie , f"/api/trips/{trip.id}/watch" , every_hours=12 )
        self.assertEqual( ( status , watch[ "enabled" ] , watch[ "every_hours" ] , watch[ "trip_name" ] ) , ( 200 , True , 12 , "Visit" ) )
        self.assertIsNotNone( watch[ "next_run" ] )
        self.assertEqual( self.post( self.user_cookie , f"/api/trips/{trip.id}/watch" , every_hours=2 )[ 0 ] , 400 )
        self.assertEqual( self.call( "GET" , "/api/watches" , cookie=self.user_cookie )[ 1 ][ "total" ] , 1 )
        status , off = self.post( self.user_cookie , f"/api/trips/{trip.id}/unwatch" )
        self.assertEqual( ( status , off[ "enabled" ] , off[ "next_run" ] ) , ( 200 , False , None ) )
        again = self.post( self.user_cookie , f"/api/trips/{trip.id}/watch" )[ 1 ]
        self.assertEqual( ( again[ "id" ] , again[ "enabled" ] , again[ "every_hours" ] ) , ( watch[ "id" ] , True , 12 ) )
        # Someone else's trip answers 404, and an unwatched one cannot be unwatched.
        self.assertEqual( self.post( self.admin_cookie , f"/api/trips/{trip.id}/watch" )[ 0 ] , 404 )
        self.assertEqual( self.call( "GET" , "/api/watches" , cookie=self.admin_cookie )[ 1 ][ "total" ] , 0 )
        other = self.make_trip( "" )
        self.assertEqual( self.post( self.user_cookie , f"/api/trips/{other.id}/unwatch" )[ 0 ] , 404 )

    def test_due_watches_run_a_few_at_a_time( self ) -> None:
        from app.core import housekeeping

        ids = [ self.make_trip( "" ).id for _ in range( 5 ) ]
        for trip_id in ids:
            watch_model.set_watch( self.store , self.user.id , trip_id , True )
        with mock.patch( "app.journey.watching.sources_and_keys" , return_value=( compose.Sources() , {} ) ) , \
                mock.patch( "app.journey.watching.check_trip" , return_value=watching.CheckResult( errors=[ "flight prices: down" ] ) ):
            note , error = housekeeping.run_watches( self.store , self.control , self.holder )
        self.assertEqual( ( note , error ) , ( "checked 3 watches" , "" ) )
        done = [ item for item in watch_model.list_watches( self.store ) if item.last_run ]
        self.assertEqual( len( done ) , 3 )
        self.assertEqual( { item.last_error for item in done } , { "flight prices: down" } )
        self.assertTrue( all( item.next_run > utc_now() + timedelta( hours=23 ) for item in done ) )

    # --- the check ---------------------------------------------------------

    def planned( self , now: datetime ) -> compose.Plan:
        start = now + timedelta( hours=2 )
        flight = Itinerary( legs=[ Leg(
            mode="flight" , origin=Place( "Columbus (CMH)" , 39.99 , -82.88 , "CMH" ) , destination=Place( "Chicago Midway (MDW)" , 41.78 , -87.75 , "MDW" ) ,
            seconds=5400 , start=iso( start ) , end=iso( start + timedelta( seconds=5400 ) ) , scheduled=True , cost=Cost( 150.0 , "USD" ) ) ] )
        rail = Itinerary( legs=[ Leg(
            mode="long_distance_rail" , origin=Place( "Cincinnati" , 39.1 , -84.5 ) , destination=Place( "Chicago Union" , 41.88 , -87.64 ) ,
            seconds=26000 , start=iso( start ) , end=iso( start + timedelta( seconds=26000 ) ) , line="Cardinal 50" , operator="Amtrak" ,
            scheduled=True , cost=Cost( 60.0 , "USD" , estimate=False ) ) ] )
        gap = compose.Gap( Place( "Columbus" , 39.99 , -82.88 ) , Place( "Chicago" , 41.78 , -87.75 ) , False , [ flight , rail ] )
        return compose.Plan( gaps=[ gap ] , trip=flight , problems=[] )

    def test_check_records_what_it_finds( self ) -> None:
        now = utc_now()
        trip = self.make_trip( iso( now + timedelta( days=3 ) ) )
        watch_model.set_watch( self.store , self.user.id , trip.id , True )
        quote = lambda amount , **more: PriceQuote( amount=amount , currency="USD" , origin="CMH" , destination="MDW" , depart="2026-12-20" , mode="flight" , source="serpapi" , ** more )
        train = TrainRun( number="50" , route="Cardinal" , origin_code="CIN" , destination_code="CHI" , service_date="2026-12-14" , state="Active" ,
                          delay_minutes=22.0 , stations=[] , updated_at="2026-12-14T10:00:00Z" )
        with mock.patch( "app.journey.compose.plan" , return_value=self.planned( now ) ) as plan , \
                mock.patch( "app.live.keys.data_keys" , return_value={ "serpapi": "k" } ) , \
                mock.patch( "app.live.prices.flight_prices" , return_value=[ quote( 99 , carrier="United" , number="UA 12" , link="https://example.test/a" ) , quote( 120 , cached=True ) ] ) as flight_prices , \
                mock.patch( "app.live.prices.amtrak_fares" , return_value=[ PriceQuote( amount=45 , currency="USD" , origin="CIN" , destination="CHI" , depart="2026-12-20" , mode="rail" , source="parsebot" ) ] ) as amtrak_fares , \
                mock.patch( "app.live.amtraker.station_near" , side_effect=[ StationTime( "CIN" , "Cincinnati" , 39.1 , -84.5 ) , StationTime( "CHI" , "Chicago" , 41.88 , -87.64 ) ] ) , \
                mock.patch( "app.live.amtraker.trains" , return_value=[ train ] ):
            status , done = self.post( self.user_cookie , f"/api/trips/{trip.id}/check" )
        self.assertEqual( status , 200 , done )
        self.assertEqual( ( done[ "error" ] , done[ "note" ] ) , ( "" , "planned for the trip's own time" ) )
        self.assertEqual( plan.call_count , 1 )
        self.assertEqual( flight_prices.call_args.args[ :2 ] , ( "CMH" , "MDW" ) )
        self.assertEqual( flight_prices.call_args.args[ 3 ] , { "serpapi": "k" } )
        self.assertEqual( amtrak_fares.call_args.args[ :2 ] , ( "CIN" , "CHI" ) )

        found = observations.list_observations( self.store , self.user.id )
        self.assertEqual( done[ "recorded" ] , len( found ) )
        key = lambda item: ( item.kind , item.route , item.source , item.value )
        got = sorted( [ ( item.kind , item.mode , item.route , item.source , item.value ) for item in found ] )
        self.assertEqual( got , sorted( [
            ( "duration" , "flight" , "Columbus→Chicago" , "plan" , 5400 ) ,
            ( "duration" , "long_distance_rail" , "Columbus→Chicago" , "plan" , 26000 ) ,
            ( "price" , "flight" , "Columbus→Chicago" , "plan" , 150 ) ,
            ( "price" , "long_distance_rail" , "Columbus→Chicago" , "plan" , 60 ) ,
            ( "price" , "flight" , "CMH→MDW" , "serpapi" , 99 ) ,
            ( "price" , "flight" , "CMH→MDW" , "serpapi" , 120 ) ,
            ( "price" , "long_distance_rail" , "CIN→CHI" , "parsebot" , 45 ) ,
            ( "delay" , "long_distance_rail" , "CIN→CHI" , "amtraker" , 22 ) ,
        ] ) )
        by_value = { ( item.kind , item.value , item.route ): item for item in found }
        linked = by_value[ ( "price" , 99 , "CMH→MDW" ) ]
        self.assertEqual( ( linked.carrier , linked.number , linked.link , linked.trip_id , linked.cached ) , ( "United" , "UA 12" , "https://example.test/a" , trip.id , False ) )
        self.assertTrue( by_value[ ( "price" , 120 , "CMH→MDW" ) ].cached )
        self.assertEqual( by_value[ ( "delay" , 22 , "CIN→CHI" ) ].number , "50" )
        self.assertEqual( by_value[ ( "duration" , 5400 , "Columbus→Chicago" ) ].depart_hour , ( now + timedelta( hours=2 ) ).astimezone( timezone.utc ).hour )
        self.assertIn( "estimated" , by_value[ ( "price" , 150 , "Columbus→Chicago" ) ].notes )
        self.assertIn( "quoted" , by_value[ ( "price" , 60 , "Columbus→Chicago" ) ].notes )
        self.assertEqual( { item.trip_id for item in found } , { trip.id } )
        # The watch notes the run.
        watch = watch_model.watch_of( self.store , self.user.id , trip.id )
        self.assertIsNotNone( watch.last_run )
        self.assertEqual( watch.last_error , "" )
        # Nothing recorded is a sighting: it cannot be deleted by hand, and "seen" lists none.
        self.assertEqual( self.call( "GET" , "/api/observations?source=seen" , cookie=self.user_cookie )[ 1 ][ "total" ] , 0 )
        self.assertEqual( self.call( "GET" , f"/api/observations?trip_id={trip.id}&kind=delay" , cookie=self.user_cookie )[ 1 ][ "total" ] , 1 )

    def test_a_failing_source_is_kept_on_the_watch( self ) -> None:
        from app.journey.geo import SourceError

        now = utc_now()
        trip = self.make_trip( iso( now + timedelta( days=1 ) ) )
        watch_model.set_watch( self.store , self.user.id , trip.id , True )
        with mock.patch( "app.journey.compose.plan" , return_value=self.planned( now ) ) , \
                mock.patch( "app.live.prices.flight_prices" , side_effect=SourceError( "Travelpayouts: 503" ) ) , \
                mock.patch( "app.live.prices.amtrak_fares" , return_value=[] ) , \
                mock.patch( "app.live.amtraker.station_near" , return_value=None ):
            status , done = self.post( self.user_cookie , f"/api/trips/{trip.id}/check" )
        self.assertEqual( status , 200 , done )
        self.assertIn( "Travelpayouts: 503" , done[ "error" ] )
        self.assertEqual( done[ "recorded" ] , 4 )   # the planner's own four
        self.assertIn( "Travelpayouts: 503" , watch_model.watch_of( self.store , self.user.id , trip.id ).last_error )

    def test_a_planner_that_fails_is_an_error_not_a_crash( self ) -> None:
        trip = self.make_trip( "" )
        with mock.patch( "app.journey.compose.plan" , side_effect=RuntimeError( "boom" ) ):
            status , done = self.post( self.user_cookie , f"/api/trips/{trip.id}/check" )
        self.assertEqual( ( status , done[ "recorded" ] ) , ( 200 , 0 ) )
        self.assertIn( "boom" , done[ "error" ] )

    def test_check_time( self ) -> None:
        now = datetime( 2026 , 12 , 14 , 12 , 0 , tzinfo=timezone.utc )   # a Monday
        future , note = watching.check_time( { "when": "2026-12-20T08:30:00Z" } , {} , now )
        self.assertEqual( ( iso( future ) , note ) , ( "2026-12-20T08:30:00Z" , "planned for the trip's own time" ) )
        # Last Wednesday 08:30 -> this coming Wednesday.
        later , note = watching.check_time( { "when": "2026-12-09T08:30:00Z" } , {} , now )
        self.assertEqual( iso( later ) , "2026-12-16T08:30:00Z" )
        self.assertIn( "next week" , note )
        # Three weeks ago, this morning's time already passed -> the Monday after.
        self.assertEqual( iso( watching.check_time( { "when": "2026-11-23T08:30:00Z" } , {} , now )[ 0 ] ) , "2026-12-21T08:30:00Z" )
        # No ask time: the itinerary's start.
        self.assertEqual( iso( watching.check_time( {} , { "start": "2026-12-30T01:00:00Z" } , now )[ 0 ] ) , "2026-12-30T01:00:00Z" )

    # --- the outlook -------------------------------------------------------

    def put( self , kind: str , value: float , seen_on: str , travel: str , route: tuple[ str , str ] = ( "CMH" , "MDW" ) , ** more: Any ) -> None:
        seen = datetime.fromisoformat( seen_on ).replace( tzinfo=timezone.utc )
        more.setdefault( "currency" , "USD" if kind == "price" else "" )
        item = observations.build( self.user.id , kind , more.pop( "mode" , "flight" ) , route[ 0 ] , route[ 1 ] , value , travel_date=travel , observed_at=seen , source="watch" , ** more )
        observations.record_many( self.store , self.user.id , [ item ] )

    def outlook( self , query: str ) -> dict[ str , Any ]:
        status , data = self.call( "GET" , "/api/observations/outlook?" + query , cookie=self.user_cookie )
        self.assertEqual( status , 200 , data )
        return data

    def test_outlook_numbers_and_a_good_price( self ) -> None:
        # Ten prices 100..190 seen 10 days before travel, then 90 seen later: 11 in the 7-13 bucket.
        for index in range( 10 ):
            self.put( "price" , 100 + 10 * index , "2026-06-01" , "2026-06-11" )
        self.put( "price" , 90 , "2026-06-02" , "2026-06-12" )
        self.put( "price" , 999 , "2026-06-02" , "2026-06-12" , currency="EUR" )   # another currency is left out
        self.put( "price" , 5 , "2026-06-02" , "2026-06-12" , route=( "ORD" , "MDW" ) )   # another route is left out
        data = self.outlook( "route=cmh→mdw&mode=flight" )
        self.assertEqual( ( data[ "count" ] , data[ "typical" ] , data[ "low" ] , data[ "high" ] , data[ "currency" ] ) , ( 11 , 140 , 100 , 180 , "USD" ) )
        self.assertEqual( data[ "latest" ][ "value" ] , 90 )
        self.assertEqual( data[ "by_days_ahead" ] , [ { "bucket": "7-13" , "count": 11 , "median": 140 } ] )
        self.assertEqual( sorted( ( row[ "weekday" ] , row[ "count" ] ) for row in data[ "by_weekday" ] ) , [ ( 3 , 10 ) , ( 4 , 1 ) ] )   # Thursday, Friday
        self.assertEqual( data[ "hint" ] , "good" )
        self.assertEqual( self.outlook( "route=CMH→MDW&currency=eur" )[ "count" ] , 1 )

    def test_outlook_high_wait_and_not_enough_data( self ) -> None:
        for index in range( 9 ):
            self.put( "price" , 100 + index , "2026-06-01" , "2026-06-11" )
        self.put( "price" , 300 , "2026-06-02" , "2026-06-12" )
        self.assertEqual( self.outlook( "route=CMH→MDW" )[ "hint" ] , "high" )

        # 8 prices at 100 seen 3 days before travel, one 200 seen 20 days before: wait.
        for _ in range( 8 ):
            self.put( "price" , 100 , "2026-06-01" , "2026-06-04" , route=( "LAX" , "SFO" ) )
        self.put( "price" , 200 , "2026-06-02" , "2026-06-22" , route=( "LAX" , "SFO" ) )
        wait = self.outlook( "route=LAX→SFO" )
        self.assertEqual( wait[ "hint" ] , "wait" )
        self.assertEqual( [ row[ "bucket" ] for row in wait[ "by_days_ahead" ] ] , [ "0-6" , "14-27" ] )

        self.put( "price" , 50 , "2026-06-01" , "2026-06-11" , route=( "AAA" , "BBB" ) )
        self.assertEqual( self.outlook( "route=AAA→BBB" )[ "hint" ] , "not_enough_data" )
        self.assertEqual( self.outlook( "route=NOPE→NOWHERE" )[ "hint" ] , "not_enough_data" )
        self.assertEqual( self.call( "GET" , "/api/observations/outlook" , cookie=self.user_cookie )[ 0 ] , 400 )

    def test_outlook_durations_and_delays( self ) -> None:
        for hour , seconds in ( ( 8 , 3600 ) , ( 8 , 4000 ) , ( 17 , 5000 ) ):
            self.put( "duration" , seconds , "2026-06-01" , "2026-06-11" , route=( "Columbus" , "Chicago" ) , mode="rail" , depart_hour=hour )
        data = self.outlook( "route=columbus→chicago&kind=duration" )
        self.assertEqual( ( data[ "count" ] , data[ "typical" ] , data[ "hint" ] ) , ( 3 , 4000 , "not_enough_data" ) )
        self.assertEqual( data[ "by_hour" ] , [ { "hour": 8 , "count": 2 , "median": 3800 } , { "hour": 17 , "count": 1 , "median": 5000 } ] )

        for minutes in ( 0 , 10 , 20 , 40 ):
            self.put( "delay" , minutes , "2026-06-01" , "2026-06-11" , route=( "CIN" , "CHI" ) , mode="rail" , number="50" )
        self.put( "delay" , -3 , "2026-06-01" , "2026-06-11" , route=( "CIN" , "CHI" ) , mode="rail" , number="51" )
        delays = self.outlook( "route=CIN→CHI&kind=delay" )
        self.assertEqual( delays[ "by_number" ] , [ { "number": "50" , "count": 4 , "median": 15 , "late_share": 0.5 } , { "number": "51" , "count": 1 , "median": -3 , "late_share": 0 } ] )


if __name__ == "__main__":
    unittest.main()
