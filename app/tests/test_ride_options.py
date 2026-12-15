"""Every way to ride one leg, and where each is booked. Transitous, the road
engines and FlixBus' city search are mocked."""
from __future__ import annotations

import unittest
from unittest import mock

from app.journey import booking , options , transitous
from app.journey.compose import Sources
from app.journey.geo import SourceError
from app.journey.model import Itinerary , Leg , Link , Place

A = Place( "Cincinnati" , 39.10 , -84.52 )
B = Place( "Columbus" , 39.96 , -82.99 )
WHEN = "2026-12-17T11:00:00Z"
CITIES = { 39.1: booking.City( "Cincinnati" , "Ohio" , "US" , "America/New_York" ) , 39.96: booking.City( "Columbus" , "Ohio" , "US" , "America/New_York" ) }


def ride( operator: str , line: str , start: str , end: str , mode: str = "coach" , before: list[ Leg ] | None = None , links=() ) -> Itinerary:
    leg = Leg( mode=mode , origin=A , destination=B , seconds=9000 , start=start , end=end , line=line , operator=operator ,
               scheduled=True , links=list( links ) )
    return Itinerary( legs=[ *( before or [] ) , leg ] , sources=[ "transitous" ] )


class RideOptions( unittest.TestCase ):
    def setUp( self ) -> None:
        self.found: dict[ str , list[ Itinerary ] ] = {}
        self.asked: list[ dict ] = []
        self.stops = [ "BUS" , "COACH" , "LONG_DISTANCE" ]

        def plan( _url , _origin , _destination , **how ):
            self.asked.append( how )
            kind = next( k for k , modes in options.KINDS.items() if modes == how[ "transit_modes" ] )
            answer = self.found.get( kind , [] )
            if isinstance( answer , Exception ):
                raise answer
            return answer

        for target , name , value in (
            ( transitous , "plan" , plan ) ,
            ( transitous , "stops_near" , lambda *_: [ { "modes": self.stops } ] ) ,
            ( booking , "city_at" , lambda _url , place: CITIES.get( round( place.lat , 2 ) , booking.City() ) ) ,
            ( booking , "_flix_city" , lambda name , _lat , _lon: "id-" + name ) ,
        ):
            patcher = mock.patch.object( target , name , value )
            patcher.start()
            self.addCleanup( patcher.stop )

    def ask( self , **how ) -> options.Options:
        return options.ride_options( Sources( flights=False ) , A , B , when=WHEN , **how )

    def test_every_operator_and_departure( self ) -> None:
        self.found[ "bus" ] = [ ride( "Greyhound-us" , "US1" , "2026-12-17T14:00:00Z" , "2026-12-17T16:30:00Z" ) ,
                                ride( "Greyhound-us" , "US1" , "2026-12-17T18:00:00Z" , "2026-12-17T20:30:00Z" ) ,
                                ride( "Barons Bus Lines" , "28" , "2026-12-17T15:00:00Z" , "2026-12-17T17:30:00Z" ) ]
        found = self.ask()
        self.assertEqual( [ ( r.operator , r.itinerary.legs[ 0 ].start[ 11:13 ] ) for r in found.rides if r.kind == "bus" ] ,
                          [ ( "Greyhound-us" , "14" ) , ( "Barons Bus Lines" , "15" ) , ( "Greyhound-us" , "18" ) ] )
        self.assertTrue( any( r.kind == "road" for r in found.rides ) )
        self.assertEqual( self.asked[ 0 ][ "window_seconds" ] , 24 * 3600 )

    def test_the_same_bus_by_way_of_a_city_bus_is_left_out( self ) -> None:
        city = Leg( mode="bus" , origin=A , destination=A , seconds=600 , start="2026-12-17T13:00:00Z" , end="2026-12-17T13:10:00Z" , operator="METRO" , scheduled=True )
        times = ( "2026-12-17T14:00:00Z" , "2026-12-17T16:30:00Z" )
        self.found[ "bus" ] = [ ride( "Greyhound-us" , "US1" , *times , before=[ city ] ) , ride( "Greyhound-us" , "US1" , *times ) ]
        buses = [ r for r in self.ask().rides if r.kind == "bus" ]
        self.assertEqual( [ r.itinerary.transfers for r in buses ] , [ 0 ] )

    def test_next_departures_when_none_in_the_window( self ) -> None:
        self.found[ "bus" ] = [ ride( "Greyhound-us" , "US1" , f"2026-12-{day}T14:00:00Z" , f"2026-12-{day}T16:30:00Z" ) for day in ( 19 , 20 , 21 , 22 ) ]
        self.assertEqual( len( [ r for r in self.ask().rides if r.kind == "bus" ] ) , options.BEYOND )

    def test_only_kinds_with_stops_are_asked( self ) -> None:
        self.stops = [ "BUS" ]
        self.ask()
        asked = sorted( ( how[ "transit_modes" ][ 0 ] , how[ "car_access" ] ) for how in self.asked )
        self.assertEqual( asked , [ ( "coach" , False ) , ( "coach" , True ) , ( "rail" , True ) ] )   # no ferry; trains only by way of a ride

    def test_one_kind_failing_keeps_the_rest( self ) -> None:
        self.found[ "train" ] = SourceError( "down" )
        self.found[ "bus" ] = [ ride( "Greyhound-us" , "US1" , "2026-12-17T14:00:00Z" , "2026-12-17T16:30:00Z" ) ]
        found = self.ask()
        self.assertEqual( [ ( p.source , p.message ) for p in found.problems ] , [ ( "train" , "down" ) ] )
        self.assertTrue( any( r.kind == "bus" for r in found.rides ) )

    def test_keyed_sources_are_never_spent( self ) -> None:
        sources = Sources( data_keys={ "serpapi": "k" } , others={ "google": mock.Mock() } )
        with mock.patch.object( options , "_flights" , return_value=[] ) as flights:
            options.ride_options( sources , A , B , when=WHEN )
        self.assertEqual( ( flights.call_args.args[ 1 ].data_keys , flights.call_args.args[ 1 ].others ) , ( {} , {} ) )

    def test_flights_have_times( self ) -> None:
        far = Place( "Seattle" , 47.6 , -122.33 )
        found = options.ride_options( Sources() , A , far , when=WHEN )
        flights = [ r.itinerary for r in found.rides if r.kind == "flight" ]
        self.assertTrue( flights )
        self.assertTrue( all( leg.start and leg.end for it in flights for leg in it.legs ) )

    def test_shop_link_has_cities_and_the_local_date( self ) -> None:
        found = self.ask( operator="Greyhound-us" , planned_start="2026-12-18T02:00:00Z" )   # the evening of the 17th in Ohio
        self.assertEqual( found.book[ 0 ].url , "https://shop.greyhound.com/search?departureCity=id-Cincinnati&arrivalCity=id-Columbus&rideDate=17.12.2026&adult=1" )
        self.assertEqual( found.compare[ 0 ].url , "https://www.wanderu.com/en-us/depart/Cincinnati%2C%20OH%2C%20USA/Columbus%2C%20OH%2C%20USA/2026-12-17/" )

    def test_two_tickets_from_one_seller_say_which( self ) -> None:
        first = Leg( mode="coach" , origin=A , destination=Place( "Dayton" , 39.76 , -84.19 ) , seconds=3600 , start="2026-12-17T14:00:00Z" ,
                     end="2026-12-17T15:00:00Z" , operator="Greyhound-us" , scheduled=True )
        self.found[ "bus" ] = [ ride( "FlixBus-us" , "2" , "2026-12-17T16:00:00Z" , "2026-12-17T18:30:00Z" , before=[ first ] ) ,
                                ride( "Greyhound-us" , "1" , "2026-12-17T17:00:00Z" , "2026-12-17T19:30:00Z" , before=[ first ] ) ]
        labels = [ [ link.label for link in r.book ] for r in self.ask().rides if r.kind == "bus" ]
        self.assertEqual( labels , [ [ "Greyhound" , "FlixBus" ] , [ "Greyhound to Dayton" , "Greyhound to Columbus" ] ] )

    def test_other_operators_keep_their_published_site( self ) -> None:
        site = Link( "Peter Pan" , "https://peterpanbus.com/" )
        self.found[ "bus" ] = [ ride( "Peter Pan" , "9" , "2026-12-17T14:00:00Z" , "2026-12-17T16:30:00Z" , links=[ site ] ) ]
        self.assertEqual( self.ask( operator="Peter Pan" ).book , [ site ] )


class ShopFallback( unittest.TestCase ):
    def test_front_page_when_the_city_search_fails( self ) -> None:
        booker = booking.Booker( "" , A , B )
        booker.start , booker.end = CITIES[ 39.1 ] , CITIES[ 39.96 ]
        with mock.patch.object( booking , "_flix_city" , side_effect=SourceError( "no" ) ):
            self.assertEqual( booker.operator( "FlixBus-us" , WHEN , [] )[ 0 ].url , "https://shop.flixbus.com/" )

    def test_example_sites_are_not_linked( self ) -> None:
        raw = { "mode": "BUS" , "agencyName": "Barons" , "agencyUrl": "https://example.com" , "duration": 60 , "scheduled": True }
        self.assertEqual( transitous._leg( raw , A , B ).links , [] )


if __name__ == "__main__":
    unittest.main()
