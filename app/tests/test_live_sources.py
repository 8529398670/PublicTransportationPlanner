"""The live data clients (app/live) against saved answers, and the data
engines' place in the key system. No network: get_json is replaced."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock

from app.journey.geo import SourceError
from app.live import amtraker , flights , prices
from app.roads import access as roads_access
from app.roads.providers import ENGINES

FIXTURES = Path( __file__ ).parent / "fixtures" / "live"
DATA_IDS = { "aerodatabox" , "aviationstack" , "travelpayouts" , "serpapi" , "parsebot" }
SECRET = "super-secret-key-1234"


def load( name: str ):
    return json.loads( ( FIXTURES / name ).read_text( encoding="utf-8" ) )


def fake( module , answers: dict[ str , object ] , calls: list | None = None ):
    """Replace module.get_json: the answer whose key is in the address."""
    def get_json( url , params=None , **kwargs ):
        if calls is not None:
            calls.append( ( url , params , kwargs.get( "headers" ) ) )
        for part , answer in answers.items():
            if part in url:
                if isinstance( answer , Exception ):
                    raise answer
                return answer
        raise AssertionError( f"unexpected request {url}" )
    return mock.patch.object( module , "get_json" , get_json )


class Amtraker( unittest.TestCase ):
    def test_a_train_run( self ) -> None:
        with fake( amtraker , { "/trains/66": load( "amtraker_train.json" ) , "/stations": load( "amtraker_stations.json" ) } ):
            runs = amtraker.trains( "66" )
        self.assertEqual( len( runs ) , 1 )
        run = runs[ 0 ]
        self.assertEqual( ( run.number , run.route , run.origin_code , run.state , run.service_date ) , ( "66" , "Northeast Regional" , run.origin_code , "Active" , "2026-12-13" ) )
        self.assertEqual( run.delay_minutes , 1.0 )     # ALX left at 21:13 for 21:12
        self.assertEqual( run.stations[ 0 ].code , "RNK" )
        self.assertNotEqual( run.stations[ 0 ].lat , 0.0 )
        self.assertEqual( run.to_dict()[ "stations" ][ 0 ][ "status" ] , "Departed" )

    def test_train_not_running_now( self ) -> None:
        # Amtraker answers [] for a train number with no run in progress.
        with fake( amtraker , { "/trains/2101": [] } ):
            self.assertEqual( amtraker.trains( "2101" ) , [] )

    def test_no_such_train( self ) -> None:
        with fake( amtraker , { "/trains/9999": {} } ):
            self.assertEqual( amtraker.trains( "9999" ) , [] )
        self.assertEqual( amtraker.trains( "6/6" ) , [] )

    def test_delay_of_the_next_station_before_departure( self ) -> None:
        stops = [ { "status": "Enroute" , "schArr": "2026-12-14T10:00:00-05:00" , "arr": "2026-12-14T09:55:00-05:00" } ]
        self.assertEqual( amtraker._delay( stops ) , -5.0 )
        self.assertIsNone( amtraker._delay( [ { "status": "Enroute" , "schArr": "x" , "arr": None } ] ) )

    def test_the_station_at_a_point( self ) -> None:
        stations = load( "amtraker_stations.json" )
        washington = stations[ "WAS" ]
        with fake( amtraker , { "/stations": stations } ):
            found = amtraker.station_near( washington[ "lat" ] + 0.001 , washington[ "lon" ] )
            nothing = amtraker.station_near( 0.0 , 0.0 )
        self.assertEqual( found.code , "WAS" )
        self.assertIsNone( nothing )


class Flights( unittest.TestCase ):
    def test_aerodatabox_schedule_keeps_the_destination( self ) -> None:
        calls: list = []
        with fake( flights , { "/flights/airports/iata/JFK/": load( "aerodatabox_departures.json" ) } , calls ):
            found = flights.schedule( "jfk" , "lax" , "2026-12-14" , { "aerodatabox": SECRET } )
        self.assertEqual( [ f.number for f in found ] , [ "DL400" , "DL400" , "UA7" , "UA7" ] )   # two half-day calls, same board
        self.assertEqual( len( calls ) , 2 )
        self.assertEqual( calls[ 0 ][ 2 ] , { "X-RapidAPI-Key": SECRET , "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com" } )
        self.assertEqual( found[ 0 ].departure , "2026-12-14T10:00-05:00" )
        self.assertEqual( found[ 0 ].source , "aerodatabox" )

    def test_aerodatabox_status( self ) -> None:
        with fake( flights , { "/flights/number/DL400/2026-12-14": load( "aerodatabox_status.json" ) } ):
            flight = flights.status( "DL 400" , "2026-12-14" , { "aerodatabox": SECRET } )
        self.assertEqual( ( flight.origin , flight.destination , flight.delay_minutes , flight.state ) , ( "JFK" , "LAX" , 12.0 , "EnRoute" ) )
        self.assertEqual( flight.arrival_estimate , "2026-12-14T13:10-08:00" )

    def test_aviationstack_fallback( self ) -> None:
        with fake( flights , { "aviationstack": load( "aviationstack_flights.json" ) } ):
            found = flights.schedule( "JFK" , "LAX" , "2026-12-14" , { "aviationstack": SECRET } )
            flight = flights.status( "DL400" , "2026-12-14" , { "aviationstack": SECRET } )
        self.assertEqual( len( found ) , 1 )
        self.assertEqual( ( found[ 0 ].number , found[ 0 ].delay_minutes , found[ 0 ].state , found[ 0 ].source ) , ( "DL400" , 20.0 , "scheduled" , "aviationstack" ) )
        self.assertEqual( flight.departure_estimate , "2026-12-14T10:20:00+00:00" )

    def test_aviationstack_errors_do_not_show_the_key( self ) -> None:
        with fake( flights , { "aviationstack": { "error": { "code": "invalid_access_key" , "message": "bad key" } } } ):
            with self.assertRaises( SourceError ) as caught:
                flights.schedule( "JFK" , "LAX" , "2026-12-14" , { "aviationstack": SECRET } )
        self.assertNotIn( SECRET , str( caught.exception ) )

    def test_no_key_means_nothing( self ) -> None:
        with fake( flights , {} ):
            self.assertEqual( flights.schedule( "JFK" , "LAX" , "2026-12-14" , {} ) , [] )
            self.assertIsNone( flights.status( "DL400" , "2026-12-14" , {} ) )
            self.assertEqual( flights.schedule( "JFK" , "LAX" , "tomorrow" , { "aerodatabox": SECRET } ) , [] )


class Prices( unittest.TestCase ):
    def setUp( self ) -> None:
        prices._serpapi_cache.clear()   # SerpApi answers are kept for hours

    def test_travelpayouts_is_cached( self ) -> None:
        calls: list = []
        with fake( prices , { "travelpayouts.com": load( "travelpayouts_prices.json" ) } , calls ):
            found = prices.flight_prices( "JFK" , "LAX" , "2026-12-20" , { "travelpayouts": SECRET } )
        self.assertEqual( [ q.amount for q in found ] , [ 189.0 , 240.0 ] )
        first = found[ 0 ]
        self.assertTrue( first.cached )
        self.assertEqual( ( first.currency , first.mode , first.number , first.source ) , ( "USD" , "flight" , "B6687" , "travelpayouts" ) )
        self.assertEqual( first.link , "https://www.aviasales.com/search/JFK2012LAX1?t=B6" )
        self.assertEqual( calls[ 0 ][ 2 ] , { "X-Access-Token": SECRET } )
        self.assertEqual( len( calls ) , 1 )

    def test_serpapi_live_with_insights( self ) -> None:
        calls: list = []
        with fake( prices , { "serpapi.com": load( "serpapi_flights.json" ) } , calls ):
            found = prices.flight_prices( "JFK" , "LAX" , "2026-12-20" , { "serpapi": SECRET } )
        self.assertEqual( len( [ c for c in calls if "/search" in c[ 0 ] ] ) , 1 )   # the other call is the free account check
        self.assertEqual( [ q.amount for q in found ] , [ 175.0 , 199.0 ] )
        best = found[ 1 ]
        self.assertEqual( ( best.typical_low , best.typical_high , best.level , best.cached , best.number ) , ( 200.0 , 320.0 , "low" , False , "B6687" ) )
        self.assertEqual( best.depart , "2026-12-20T06:00" )
        self.assertTrue( best.found_at )

    def test_a_whole_month_goes_to_travelpayouts_only( self ) -> None:
        calls: list = []
        with fake( prices , { "travelpayouts.com": load( "travelpayouts_prices.json" ) } , calls ):
            prices.flight_prices( "JFK" , "LAX" , "2026-12" , { "travelpayouts": SECRET , "serpapi": SECRET } )
        self.assertEqual( len( calls ) , 1 )

    def test_one_source_failing_keeps_the_other( self ) -> None:
        with fake( prices , { "travelpayouts.com": SourceError( "HTTP 401" ) , "serpapi.com": load( "serpapi_flights.json" ) } ):
            self.assertEqual( len( prices.flight_prices( "JFK" , "LAX" , "2026-12-20" , { "travelpayouts": SECRET , "serpapi": SECRET } ) ) , 2 )
        with fake( prices , { "travelpayouts.com": SourceError( "HTTP 401" ) } ):
            with self.assertRaises( SourceError ):
                prices.flight_prices( "JFK" , "LAX" , "2026-12-20" , { "travelpayouts": SECRET } )

    def test_parsebot_amtrak_fares( self ) -> None:
        calls: list = []
        with fake( prices , { "api.parse.bot": load( "parsebot_trains.json" ) } , calls ):
            found = prices.amtrak_fares( "nyp" , "was" , "2026-12-20" , { "parsebot": SECRET } )
        self.assertEqual( [ ( q.amount , q.fare_class ) for q in found ] , [ ( 89.0 , "" ) , ( 120.0 , "Coach" ) , ( 210.0 , "Business" ) ] )
        self.assertEqual( ( found[ 0 ].mode , found[ 0 ].origin , found[ 0 ].number ) , ( "rail" , "NYP" , "66" ) )
        self.assertEqual( calls[ 0 ][ 2 ] , { "X-API-Key": SECRET } )

    def test_odd_parsebot_answers_give_nothing( self ) -> None:
        for answer in ( {} , [] , "x" , { "trains": [ { "train_number": "1" } ] } ):
            with fake( prices , { "api.parse.bot": answer } ):
                self.assertEqual( prices.amtrak_fares( "NYP" , "WAS" , "2026-12-20" , { "parsebot": SECRET } ) , [] )

    def test_no_key_means_nothing( self ) -> None:
        with fake( prices , {} ):
            self.assertEqual( prices.flight_prices( "JFK" , "LAX" , "2026-12-20" , {} ) , [] )
            self.assertEqual( prices.amtrak_fares( "NYP" , "WAS" , "2026-12-20" , {} ) , [] )


class DataEngines( unittest.TestCase ):
    def access( self , keys: dict[ str , str ] ) -> roads_access.Access:
        urls = { "valhalla": "https://v.example" , "osrm": "https://o.example" , "ors": "https://r.example" , "graphhopper": "https://graphhopper.com/api/1" }
        return roads_access.Access( keys=keys , urls=urls , timeout=5.0 )

    def test_they_are_registered_as_keyed_data_sources( self ) -> None:
        for engine_id in DATA_IDS:
            engine = ENGINES[ engine_id ]
            self.assertEqual( ( engine.kind , engine.needs_key , engine.url_key ) , ( "data" , True , "" ) )
            self.assertTrue( callable( engine.test ) )

    def test_road_routing_ignores_them( self ) -> None:
        access = self.access( { engine_id: "abcd1234efgh" for engine_id in DATA_IDS } )
        self.assertEqual( set( access.usable_ids() ) & DATA_IDS , set() )
        self.assertEqual( access.usable_ids( sorted( DATA_IDS ) ) , [] )
        self.assertTrue( access.usable( "serpapi" ) )   # usable as a key holder, not as a route
        self.assertEqual( ENGINES[ "ors" ].kind , "road" )

    def test_roads_never_ask_a_data_engine_to_drive( self ) -> None:
        asked: list[ str ] = []

        def cached_fetch( engine , points , ask , key , url , timeout ):
            asked.append( engine.id )
            raise roads_access.ProviderError( "no" )

        with mock.patch.object( roads_access , "cached_fetch" , cached_fetch ):
            roads_access.drive( self.access( { engine_id: "abcd1234efgh" for engine_id in DATA_IDS } ) , [ ( 1.0 , 1.0 ) , ( 1.1 , 1.1 ) ] )
        self.assertFalse( set( asked ) & DATA_IDS )
        self.assertTrue( asked )

    def test_their_tests_use_the_key_and_report( self ) -> None:
        for engine_id in DATA_IDS:
            with mock.patch( "app.journey.geo.get_json" , return_value={ "iata": "JFK" , "total_searches_left": 5 , "success": True } ) as called:
                message = ENGINES[ engine_id ].test( SECRET , 5.0 )
            self.assertTrue( message , engine_id )
            self.assertTrue( called.called )
            self.assertFalse( called.call_args.kwargs[ "cache" ] )

    def test_a_refused_key_is_an_error_without_the_key( self ) -> None:
        with mock.patch( "app.journey.geo.get_json" , side_effect=SourceError( "HTTP 401 from serpapi.com" ) ):
            with self.assertRaises( roads_access.ProviderError ) as caught:
                ENGINES[ "serpapi" ].test( SECRET , 5.0 )
        self.assertNotIn( SECRET , str( caught.exception ) )

    def test_data_keys_come_from_the_key_system( self ) -> None:
        from app.live import keys

        keyed = roads_access.Access( keys={ "ors": "abcd1234efgh" , "serpapi": SECRET } , urls={} , timeout=5.0 )
        with mock.patch.object( keys , "access_for" , return_value=keyed ):
            self.assertEqual( keys.data_keys( object() ) , { "serpapi": SECRET } )


if __name__ == "__main__":
    unittest.main()


class SerpApiBudget( unittest.TestCase ):
    """The free plan has 250 searches a month: answers are reused for hours,
    and it rests when few searches are left."""

    def setUp( self ) -> None:
        prices._serpapi_cache.clear()

    def test_same_search_is_reused( self ) -> None:
        calls: list = []
        with fake( prices , { "serpapi.com/account": { "total_searches_left": 200 } ,
                              "serpapi.com/search": load( "serpapi_flights.json" ) } , calls ):
            prices.flight_prices( "CMH" , "ORD" , "2027-01-20" , { "serpapi": "k" } )
            prices.flight_prices( "CMH" , "ORD" , "2027-01-20" , { "serpapi": "k" } )
        self.assertEqual( len( [ c for c in calls if "/search" in c[ 0 ] ] ) , 1 )

    def test_rests_when_nearly_used_up( self ) -> None:
        calls: list = []
        with fake( prices , { "serpapi.com/account": { "total_searches_left": 3 } ,
                              "serpapi.com/search": load( "serpapi_flights.json" ) } , calls ):
            with self.assertRaises( SourceError ):
                prices.flight_prices( "CMH" , "ORD" , "2027-01-20" , { "serpapi": "k" } )
        self.assertFalse( [ c for c in calls if "/search" in c[ 0 ] ] )
