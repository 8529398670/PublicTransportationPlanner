"""Greyhound and FlixBus fares: the shop's answer read, put on the right rides
of a trip, and recorded by a watch. The shop is mocked."""
from __future__ import annotations

import unittest
from typing import Any
from unittest import mock

from app.journey import booking , coaches , compose , options , transitous , watching
from app.journey.compose import Sources
from app.journey.geo import SourceError
from app.journey.model import Cost , Itinerary , Leg , Place
from app.live import coaches as shop

DAYTON = Place( "Dayton" , 39.76 , -84.19 )
PITTSBURGH = Place( "Pittsburgh" , 40.44 , -79.99 )
NEW_YORK = Place( "New York" , 40.76 , -73.99 )
CITIES = { p.lat: booking.City( p.name , region , "US" , "America/New_York" ) for p , region in
           ( ( DAYTON , "Ohio" ) , ( PITTSBURGH , "Pennsylvania" ) , ( NEW_YORK , "New York" ) ) }
WHEN = "2030-12-18T05:00:00Z"


def result( depart: str , arrive: str , total: float , status: str = "available" , seats: int | None = 21 ) -> dict[ str , Any ]:
    return { "status": status , "departure": { "date": depart } , "arrival": { "date": arrive } , "available": { "seats": seats } ,
             "price": { "total": total , "total_with_platform_fee": round( total + 3.99 , 2 ) if total else 0 } }


def answer( *results: dict[ str , Any ] ) -> dict[ str , Any ]:
    return { "trips": [ { "results": { str( n ): r for n , r in enumerate( results ) } } ] }


def coach( origin: Place , destination: Place , start: str , end: str , operator: str = "Greyhound-us" ) -> Leg:
    return Leg( mode="coach" , origin=origin , destination=destination , seconds=9000 , start=start , end=end , operator=operator , line="US1" , scheduled=True )


class ShopTest( unittest.TestCase ):
    """The shop's search and its city list are mocked; asked keeps what was asked."""

    def setUp( self ) -> None:
        self.asked: list[ tuple[ str , str , str , str ] ] = []
        self.sold: dict[ tuple[ str , str , str ] , Any ] = {}

        def get_json( _url: str , params: dict[ str , str ] , **_how: Any ) -> Any:
            key = ( params[ "from_city_id" ] , params[ "to_city_id" ] , params[ "departure_date" ] )
            self.asked.append( ( *key , params[ "currency" ] ) )
            found = self.sold.get( key , answer() )
            if isinstance( found , Exception ):
                raise found
            return found

        for target , name , value in (
            ( shop , "get_json" , get_json ) ,
            ( shop , "_cache" , {} ) ,
            ( booking , "city_at" , lambda _url , place: CITIES.get( place.lat , booking.City() ) ) ,
            ( booking , "_flix_city" , lambda name , _lat , _lon: name ) ,
            ( booking , "_megabus_list" , lambda _origin="": () ) ,
        ):
            patcher = mock.patch.object( target , name , value )
            patcher.start()
            self.addCleanup( patcher.stop )


class Search( ShopTest ):
    def test_fares_include_the_booking_fee( self ) -> None:
        found = shop.parse( answer( result( "2030-12-18T16:00:00-05:00" , "2030-12-19T06:40:00-05:00" , 118.99 ) ) , "USD" )
        self.assertEqual( [ ( f.amount , f.currency , f.seats , f.on_sale ) for f in found ] , [ ( 122.98 , "USD" , 21 , True ) ] )

    def test_an_answer_of_another_shape_is_no_fares( self ) -> None:
        for odd in ( None , [] , {} , { "trips": [ None ] } , { "trips": [ { "results": [] } ] } , answer( { "status": "available" } ) ,
                     answer( result( "2030-12-18T16:00:00" , "2030-12-19T06:40:00" , 5 ) ) ):
            self.assertEqual( shop.parse( odd , "USD" ) , [] )

    def test_a_day_is_asked_for_once( self ) -> None:
        shop.search( "a" , "b" , "2030-12-18" , "USD" )
        shop.search( "a" , "b" , "2030-12-18" , "USD" )
        self.assertEqual( self.asked , [ ( "a" , "b" , "18.12.2030" , "USD" ) ] )

    def test_euros_where_the_shop_does_not_take_the_currency( self ) -> None:
        self.sold[ ( "a" , "b" , "18.12.2030" ) ] = SourceError( "HTTP 400: Currency GEL is not valid!" )
        with self.assertRaises( SourceError ):
            shop.search( "a" , "b" , "2030-12-18" , "GEL" )
        self.assertEqual( [ row[ 3 ] for row in self.asked ] , [ "GEL" , "EUR" ] )


class Prices( ShopTest ):
    def test_the_departure_with_the_same_times( self ) -> None:
        self.sold[ ( "Dayton" , "New York" , "18.12.2030" ) ] = answer(
            result( "2030-12-18T11:20:00-05:00" , "2030-12-19T04:20:00-05:00" , 130.99 ) ,
            result( "2030-12-18T16:00:00-05:00" , "2030-12-19T06:40:00-05:00" , 118.99 , seats=3 ) )
        leg = coach( DAYTON , NEW_YORK , "2030-12-18T21:00:00Z" , "2030-12-19T11:45:00Z" )
        other = coach( DAYTON , NEW_YORK , "2030-12-18T23:00:00Z" , "2030-12-19T11:45:00Z" )
        self.assertEqual( coaches.price( "" , [ Itinerary( [ leg ] ) , Itinerary( [ other ] ) ] ) , [] )
        self.assertEqual( leg.cost , Cost( 122.98 , "USD" , estimate=False ) )
        self.assertIn( "3 seats left" , leg.notes )
        self.assertIn( "departureCity=Dayton&arrivalCity=New+York&rideDate=18.12.2030" , leg.links[ 0 ].url )
        self.assertIsNone( other.cost )
        self.assertEqual( len( self.asked ) , 1 )

    def test_each_departure_is_looked_up_on_its_own_local_day( self ) -> None:
        evening = coach( DAYTON , NEW_YORK , "2030-12-18T02:00:00Z" , "2030-12-18T16:00:00Z" )   # the 17th in Ohio
        day = coach( DAYTON , NEW_YORK , "2030-12-18T21:00:00Z" , "2030-12-19T11:40:00Z" )
        coaches.price( "" , [ Itinerary( [ evening ] ) , Itinerary( [ day ] ) ] )
        self.assertEqual( sorted( row[ 2 ] for row in self.asked ) , [ "17.12.2030" , "18.12.2030" ] )

    def connection( self ) -> list[ Leg ]:
        return [ coach( DAYTON , PITTSBURGH , "2030-12-18T13:00:00Z" , "2030-12-18T18:00:00Z" ) ,
                 Leg( mode="walk" , origin=PITTSBURGH , destination=PITTSBURGH , seconds=60 ) ,
                 coach( PITTSBURGH , NEW_YORK , "2030-12-18T19:00:00Z" , "2030-12-19T02:00:00Z" , "FlixBus-us" ) ]

    def test_a_connection_is_one_ticket( self ) -> None:
        self.sold[ ( "Dayton" , "New York" , "18.12.2030" ) ] = answer( result( "2030-12-18T08:00:00-05:00" , "2030-12-18T21:00:00-05:00" , 100 ) )
        legs = self.connection()
        coaches.price( "" , [ Itinerary( legs ) ] )
        self.assertEqual( Itinerary( legs ).costs() , { "USD": 103.99 } )
        self.assertIn( "to New York" , legs[ 0 ].notes )
        self.assertIn( "Included" , legs[ 2 ].notes )
        self.assertEqual( legs[ 0 ].links , legs[ 2 ].links )

    def test_a_connection_not_sold_as_one_is_two_tickets( self ) -> None:
        self.sold[ ( "Dayton" , "Pittsburgh" , "18.12.2030" ) ] = answer( result( "2030-12-18T08:00:00-05:00" , "2030-12-18T13:00:00-05:00" , 40 ) )
        self.sold[ ( "Pittsburgh" , "New York" , "18.12.2030" ) ] = answer( result( "2030-12-18T14:00:00-05:00" , "2030-12-18T21:00:00-05:00" , 50 ) )
        legs = self.connection()
        coaches.price( "" , [ Itinerary( legs ) ] )
        self.assertEqual( [ legs[ 0 ].cost.amount , legs[ 2 ].cost.amount ] , [ 43.99 , 53.99 ] )
        self.assertNotEqual( legs[ 0 ].links , legs[ 2 ].links )

    def test_sold_out_has_no_fare_and_says_so( self ) -> None:
        self.sold[ ( "Dayton" , "New York" , "18.12.2030" ) ] = answer( result( "2030-12-18T16:00:00-05:00" , "2030-12-19T06:40:00-05:00" , 0 , status="full" ) )
        leg = coach( DAYTON , NEW_YORK , "2030-12-18T21:00:00Z" , "2030-12-19T11:40:00Z" )
        coaches.price( "" , [ Itinerary( [ leg ] ) ] )
        self.assertIsNone( leg.cost )
        self.assertIn( "not selling" , leg.notes )

    def test_a_shop_that_is_down_is_a_problem_not_a_crash( self ) -> None:
        self.sold[ ( "Dayton" , "New York" , "18.12.2030" ) ] = SourceError( "down" )
        leg = coach( DAYTON , NEW_YORK , "2030-12-18T21:00:00Z" , "2030-12-19T11:40:00Z" )
        self.assertEqual( coaches.price( "" , [ Itinerary( [ leg ] ) ] ) , [ "down" ] )
        self.assertIsNone( leg.cost )

    def test_past_days_and_other_companies_are_not_asked( self ) -> None:
        coaches.price( "" , [ Itinerary( [ coach( DAYTON , NEW_YORK , "2020-12-18T21:00:00Z" , "2020-12-19T11:40:00Z" ) ] ) ,
                              Itinerary( [ coach( DAYTON , NEW_YORK , "2030-12-18T21:00:00Z" , "2030-12-19T11:40:00Z" , "Barons Bus Lines" ) ] ) ] )
        self.assertEqual( self.asked , [] )


class InTheApp( ShopTest ):
    def rides( self , fares: bool ) -> options.Options:
        found = [ Itinerary( [ coach( DAYTON , NEW_YORK , "2030-12-18T21:00:00Z" , "2030-12-19T11:40:00Z" ) ] , sources=[ "transitous" ] ) ]
        with mock.patch.object( transitous , "plan" , lambda *_a , **how: found if "coach" in how[ "transit_modes" ] else [] ) , \
             mock.patch.object( transitous , "stops_near" , lambda *_: [ { "modes": [ "COACH" ] } ] ):
            return options.ride_options( Sources( flights=False , coach_fares=fares ) , DAYTON , NEW_YORK , when=WHEN )

    def test_rides_and_the_shop_link_show_fares( self ) -> None:
        self.sold[ ( "Dayton" , "New York" , "18.12.2030" ) ] = answer(
            result( "2030-12-18T16:00:00-05:00" , "2030-12-19T06:40:00-05:00" , 118.99 ) ,
            result( "2030-12-19T02:35:00-05:00" , "2030-12-19T16:25:00-05:00" , 20 ) )   # after midnight: the next day's
        found = self.rides( True )
        bus = next( r for r in found.rides if r.kind == "bus" )
        self.assertEqual( bus.itinerary.costs() , { "USD": 122.98 } )
        self.assertEqual( [ link.label for link in bus.book ] , [ "Greyhound" ] )
        self.assertEqual( found.compare[ 0 ].label , "Greyhound (from 122.98 USD)" )

    def test_nothing_is_asked_when_switched_off( self ) -> None:
        self.assertEqual( self.rides( False ).compare[ 0 ].label , "Greyhound" )
        self.assertEqual( self.asked , [] )

    def test_a_ticket_with_no_known_fare_is_not_ranked_as_free( self ) -> None:
        unknown = Itinerary( [ coach( DAYTON , NEW_YORK , "2030-12-18T21:00:00Z" , "2030-12-19T11:40:00Z" , "Barons Bus Lines" ) ] )
        cheap = Itinerary( [ coach( DAYTON , NEW_YORK , "2030-12-18T22:00:00Z" , "2030-12-19T12:40:00Z" ) ] )
        cheap.legs[ 0 ].line , cheap.legs[ 0 ].cost = "US2" , Cost( 30 , "USD" , estimate=False )
        self.assertEqual( compose.rank( [ unknown , cheap ] , "cheapest" , 5 )[ 0 ] , cheap )

    def test_a_watch_records_the_lowest_fare_of_the_day( self ) -> None:
        self.sold[ ( "Dayton" , "New York" , "18.12.2030" ) ] = answer(
            result( "2030-12-18T11:20:00-05:00" , "2030-12-19T04:20:00-05:00" , 130.99 ) ,
            result( "2030-12-18T16:00:00-05:00" , "2030-12-19T06:40:00-05:00" , 118.99 ) )
        ticket = ( DAYTON , NEW_YORK , "2030-12-18T16:20:00Z" )
        seen: list[ tuple ] = []
        checked = watching.CheckResult( note="note" )
        watching._coaches( "" , [ ticket , ticket , ( DAYTON , DAYTON , WHEN ) ] , lambda *what , **more: seen.append( ( what , more ) ) , checked , set() )
        self.assertEqual( [ what for what , _more in seen ] , [ ( "price" , "coach" , "Dayton" , "New York" , 122.98 ) ] )
        self.assertEqual( ( seen[ 0 ][ 1 ][ "source" ] , seen[ 0 ][ 1 ][ "carrier" ] , seen[ 0 ][ 1 ][ "travel_date" ] ) , ( "coaches" , "Greyhound" , "2030-12-18" ) )
        self.assertIn( "coaches" , watching.models.SOURCES )
        self.assertEqual( checked.errors , [] )


if __name__ == "__main__":
    unittest.main()
