"""The planner's use of live sources: delays from Transitous' realtime
fields, live Amtrak status from Amtraker, and real scheduled flights (with a
price when one is found) instead of estimates. The sources are mocked."""
from __future__ import annotations

import unittest
from datetime import timedelta
from unittest import mock

from app.journey import compose , transitous
from app.journey.geo import iso , now_iso , parse_time
from app.journey.model import Itinerary , Leg , Place
from app.journey.road import RoadContext
from app.live import amtraker , flights as live_flights , prices as live_prices
from app.live.types import FlightSchedule , PriceQuote , StationTime , TrainRun


def later( hours: float ) -> str:
    return iso( parse_time( now_iso() ) + timedelta( hours=hours ) )


class TransitousRealtime( unittest.TestCase ):
    def raw( self , **extra ) -> dict:
        leg = { "mode": "BUS" , "routeShortName": "M104" , "agencyName": "MTA" , "duration": 600 , "scheduled": True ,
                "from": { "name": "A" , "lat": 1.0 , "lon": 1.0 } , "to": { "name": "B" , "lat": 1.1 , "lon": 1.1 } ,
                "startTime": "2026-12-14T10:07:00Z" , "scheduledStartTime": "2026-12-14T10:00:00Z" ,
                "endTime": "2026-12-14T10:17:00Z" , "tripShortName": "1234" }
        leg.update( extra )
        return leg

    def test_late_bus( self ) -> None:
        leg = transitous._leg( self.raw( realTime=True ) , Place( "a" , 1 , 1 ) , Place( "b" , 2 , 2 ) )
        self.assertEqual( ( leg.live.state , leg.live.delay_minutes , leg.number ) , ( "late" , 7.0 , "1234" ) )

    def test_no_realtime_no_live( self ) -> None:
        leg = transitous._leg( self.raw( realTime=False ) , Place( "a" , 1 , 1 ) , Place( "b" , 2 , 2 ) )
        self.assertIsNone( leg.live )

    def test_cancelled( self ) -> None:
        leg = transitous._leg( self.raw( realTime=False , cancelled=True ) , Place( "a" , 1 , 1 ) , Place( "b" , 2 , 2 ) )
        self.assertEqual( leg.live.state , "cancelled" )

    def test_fare_page_link( self ) -> None:
        leg = transitous._leg( self.raw( agencyFareUrl="https://example.org/fares" ) , Place( "a" , 1 , 1 ) , Place( "b" , 2 , 2 ) )
        self.assertEqual( leg.links[ 0 ].url , "https://example.org/fares" )


class AmtrakLive( unittest.TestCase ):
    def test_train_gets_its_delay( self ) -> None:
        start = later( 2 )
        leg = Leg( mode="rail" , origin=Place( "PHL" , 39.9557 , -75.1820 ) , destination=Place( "NYP" , 40.75 , -73.99 ) ,
                   seconds=5400 , start=start , operator="Amtrak" , number="66" , scheduled=True )
        station = StationTime( code="PHL" , name="Philadelphia" , lat=39.9557 , lon=-75.1820 ,
                               scheduled_departure=start , departure=iso( parse_time( start ) + timedelta( minutes=12 ) ) )
        run = TrainRun( number="66" , route="Northeast Regional" , origin_code="RNK" , destination_code="BOS" ,
                        service_date=start[ :10 ] , state="Active" , delay_minutes=12 , stations=[ station ] , updated_at=now_iso() )
        with mock.patch.object( amtraker , "trains" , return_value=[ run ] ) as asked:
            compose._amtrak_live( [ Itinerary( legs=[ leg ] ) ] )
        asked.assert_called_once_with( "66" )
        self.assertEqual( ( leg.live.state , leg.live.delay_minutes , leg.live.source ) , ( "late" , 12.0 , "amtraker" ) )

    def test_other_operators_are_not_asked( self ) -> None:
        leg = Leg( mode="rail" , origin=Place( "a" , 1 , 1 ) , destination=Place( "b" , 2 , 2 ) , seconds=60 , start=later( 1 ) ,
                   operator="SEPTA" , number="9701" , scheduled=True )
        with mock.patch.object( amtraker , "trains" ) as asked:
            compose._amtrak_live( [ Itinerary( legs=[ leg ] ) ] )
        asked.assert_not_called()
        self.assertIsNone( leg.live )


class RealFlights( unittest.TestCase ):
    def sources( self ) -> compose.Sources:
        return compose.Sources( road=RoadContext() , data_keys={ "aerodatabox": "k" , "travelpayouts": "t" } )

    def test_schedule_and_price_replace_the_estimate( self ) -> None:
        dep = later( 6 )
        arr = iso( parse_time( dep ) + timedelta( minutes=75 ) )
        flight = FlightSchedule( number="AA 1234" , airline="American" , origin="CMH" , destination="ORD" , departure=dep ,
                                 arrival=arr , source="aerodatabox" )
        quote = PriceQuote( amount=129.0 , currency="USD" , origin="CMH" , destination="ORD" , depart=dep[ :10 ] , mode="flight" ,
                            number="AA1234" , link="https://example.org/book" , cached=True , source="travelpayouts" )
        with mock.patch.object( live_flights , "schedule" , return_value=[ flight ] ) , \
                mock.patch.object( live_prices , "flight_prices" , return_value=[ quote ] ):
            leg = compose._scheduled_flight( self.sources() , "CMH" , "ORD" , parse_time( now_iso() ) , [] )
        self.assertEqual( ( leg.number , leg.operator , leg.start , leg.uncertain ) , ( "AA 1234" , "American" , dep , False ) )
        self.assertEqual( leg.seconds , 75 * 60 )
        self.assertEqual( ( leg.cost.amount , leg.cost.currency , leg.cost.estimate ) , ( 129.0 , "USD" , True ) )   # cached price
        self.assertEqual( leg.links[ 0 ].url , "https://example.org/book" )

    def test_flights_before_ready_are_skipped( self ) -> None:
        early = FlightSchedule( number="AA 1" , airline="American" , origin="CMH" , destination="ORD" , departure=later( 0.5 ) ,
                                arrival=later( 2 ) , source="aerodatabox" )
        with mock.patch.object( live_flights , "schedule" , return_value=[ early ] ) , \
                mock.patch.object( live_prices , "flight_prices" , return_value=[] ):
            leg = compose._scheduled_flight( self.sources() , "CMH" , "ORD" , parse_time( later( 1 ) ) , [] )
        self.assertIsNone( leg )

    def test_no_keys_keeps_the_estimate( self ) -> None:
        ask = compose.Ask( points=[ Place( "Columbus" , 39.9612 , -82.9988 ) , Place( "Chicago" , 41.8781 , -87.6298 ) ] , modes=[ "flight" , "taxi" ] )
        with mock.patch.object( live_flights , "schedule" ) as asked:
            found = compose._flights( ask , compose.Sources( road=RoadContext() ) , ask.points[ 0 ] , ask.points[ 1 ] )
        asked.assert_not_called()
        self.assertTrue( found and all( leg.uncertain for it in found for leg in it.legs if leg.mode == "flight" ) )


if __name__ == "__main__":
    unittest.main()
