"""Official city taxi rates (app/journey/data/city_rates.yaml, app/journey/fares.py)
and how a taxi leg picks its price (app/journey/road.py). No network."""
from __future__ import annotations

import unittest
from urllib.parse import urlparse

from app.journey import fares , road
from app.journey.model import Place

MIDTOWN = ( 40.7580 , -73.9855 )
JFK = ( 40.6413 , -73.7781 )
NOWHERE = ( 0.0 , 0.0 )


def place( point: tuple[ float , float ] ) -> Place:
    return Place( lat=point[ 0 ] , lon=point[ 1 ] , name="" )


def context( overrides: dict | None = None ) -> road.RoadContext:
    return road.RoadContext( drive=None , country=lambda lat , lon: "US" if lat > 10 else "KE" , overrides=overrides or {} )


class TheFile( unittest.TestCase ):
    def test_it_loads_and_every_entry_is_complete( self ) -> None:
        cities , flats = fares.load_city_rates()
        self.assertGreaterEqual( len( cities ) , 10 )
        self.assertGreaterEqual( len( flats ) , 3 )
        ids = [ city.id for city in cities ]
        self.assertEqual( len( ids ) , len( set( ids ) ) )
        for city in cities:
            with self.subTest( city=city.id ):
                self.assertTrue( city.name and city.currency and len( city.country ) == 2 )
                self.assertTrue( -90 <= city.lat <= 90 and -180 <= city.lon <= 180 and city.radius_km > 0 )
                self.assertGreater( city.rate.base , 0 )
                self.assertTrue( city.rate.per_km > 0 or city.tiers )
                self.assertGreaterEqual( city.rate.per_min , 0 )
                self.assertIn( city.confidence , ( "official" , "derived" , "press" ) )
                self.assertEqual( urlparse( city.source ).scheme , "https" )
                self.assertRegex( city.checked , r"^\d{4}-\d{2}-\d{2}$" )
                self.assertTrue( city.effective )
        for flat in flats:
            with self.subTest( flat=flat.name ):
                self.assertTrue( flat.name and flat.currency and flat.amount > 0 and flat.notes )
                self.assertTrue( flat.origin and flat.destination )
                self.assertEqual( urlparse( flat.source ).scheme , "https" )
                self.assertRegex( flat.checked , r"^\d{4}-\d{2}-\d{2}$" )

    def test_a_missing_field_is_named( self ) -> None:
        with self.assertRaisesRegex( ValueError , "source" ):
            fares.parse_city_rates( { "cities": [ { "id": "x" , "name": "X" , "country": "US" , "lat": 1 , "lon": 1 , "radius_km": 5 , "currency": "USD" ,
                                                     "rate": { "base": 1 , "per_km": 1 , "per_min": 0 , "minimum": 0 } , "effective": "2026" , "checked": "2026-12-14" } ] } )

    def test_it_is_read_once( self ) -> None:
        self.assertIs( fares.cities() , fares.cities() )


class Lookups( unittest.TestCase ):
    def test_manhattan_is_new_york( self ) -> None:
        city = fares.city_at( *MIDTOWN )
        self.assertIsNotNone( city )
        self.assertEqual( ( city.id , city.currency ) , ( "nyc" , "USD" ) )

    def test_outside_every_city_is_none( self ) -> None:
        self.assertIsNone( fares.city_at( *NOWHERE ) )
        self.assertIsNone( fares.city_at( 35.0 , -100.0 ) )

    def test_the_nearest_centre_wins( self ) -> None:
        self.assertEqual( fares.city_at( 48.8566 , 2.3522 ).id , "paris" )
        self.assertEqual( fares.city_at( 22.30 , 114.17 ).id , "hongkong" )

    def test_jfk_and_midtown_have_a_flat_fare_either_way( self ) -> None:
        for a , b in ( ( JFK , MIDTOWN ) , ( MIDTOWN , JFK ) ):
            flat = fares.flat_fare( a , b )
            self.assertIsNotNone( flat )
            self.assertEqual( ( flat.amount , flat.currency ) , ( 70.0 , "USD" ) )

    def test_jfk_to_brooklyn_has_none( self ) -> None:
        self.assertIsNone( fares.flat_fare( JFK , ( 40.6782 , -73.9442 ) ) )

    def test_paris_airports_by_bank( self ) -> None:
        cdg = ( 49.0097 , 2.5479 )
        self.assertEqual( fares.flat_fare( cdg , ( 48.8738 , 2.2950 ) ).amount , 56.0 )     # right bank, near the Arc de Triomphe
        self.assertEqual( fares.flat_fare( ( 48.8450 , 2.3330 ) , cdg ).amount , 65.0 )     # left bank, near Montparnasse


class Cost( unittest.TestCase ):
    def test_the_meter_adds_flag_distance_and_slow_time( self ) -> None:
        city = fares.city_at( *MIDTOWN )
        cost = fares.city_cost( city , 5000 , 900 )
        expected = 3.00 + 1.50 + 5 * 2.1747 + 0.70 * fares.TIME_SHARE * 15
        self.assertAlmostEqual( cost.amount , expected , delta=0.01 )
        self.assertEqual( cost.currency , "USD" )

    def test_the_flag_fall_covers_the_first_distance( self ) -> None:
        city = next( found for found in fares.cities() if found.id == "hongkong" )
        self.assertAlmostEqual( fares.city_cost( city , 1500 , 0 ).amount , 29.0 , delta=0.01 )
        self.assertAlmostEqual( fares.city_cost( city , 5000 , 0 ).amount , 29 + 3 * 10.5 , delta=0.6 )

    def test_the_rate_changes_with_the_distance( self ) -> None:
        city = next( found for found in fares.cities() if found.id == "berlin" )
        self.assertAlmostEqual( fares.city_cost( city , 10000 , 0 ).amount , 4.30 + 3 * 2.80 + 4 * 2.60 + 3 * 2.10 , delta=0.5 )

    def test_the_minimum_holds( self ) -> None:
        city = next( found for found in fares.cities() if found.id == "paris" )
        self.assertEqual( fares.city_cost( city , 300 , 60 ).amount , 8.0 )


class TaxiLegs( unittest.TestCase ):
    def taxi( self , start: tuple[ float , float ] , end: tuple[ float , float ] , overrides: dict | None = None ):
        return road.leg( context( overrides ) , place( start ) , place( end ) , "taxi" )

    def test_midtown_to_midtown_uses_the_city_meter( self ) -> None:
        leg = self.taxi( MIDTOWN , ( 40.7484 , -73.9857 ) )
        self.assertIn( "New York City" , leg.notes )
        self.assertIn( "meter rate" , leg.notes )
        self.assertEqual( leg.cost.currency , "USD" )
        _currency , rates , _apps , _hail = fares.country( "US" )
        city = fares.city_at( *MIDTOWN )
        self.assertAlmostEqual( leg.cost.amount , fares.city_cost( city , leg.meters , leg.seconds ).amount , delta=0.01 )
        self.assertNotAlmostEqual( leg.cost.amount , fares.estimate( "taxi" , leg.meters , leg.seconds , "US" ).amount , delta=0.001 )

    def test_jfk_to_midtown_is_the_flat_fare( self ) -> None:
        leg = self.taxi( JFK , MIDTOWN )
        self.assertIn( "Official flat fare" , leg.notes )
        self.assertEqual( leg.cost.amount , 71.5 )

    def test_outside_every_city_it_is_the_country_rate( self ) -> None:
        leg = self.taxi( NOWHERE , ( 0.0 , 0.05 ) )
        self.assertEqual( leg.notes , "" )
        self.assertAlmostEqual( leg.cost.amount , fares.estimate( "taxi" , leg.meters , leg.seconds , "KE" ).amount , delta=2 )

    def test_a_trip_far_out_of_town_is_the_country_rate( self ) -> None:
        leg = self.taxi( MIDTOWN , ( 42.3601 , -71.0589 ) )     # New York to Boston
        self.assertNotIn( "New York" , leg.notes )
        self.assertAlmostEqual( leg.cost.amount , fares.estimate( "taxi" , leg.meters , leg.seconds , "US" ).amount , delta=1 )

    def test_a_persons_own_fare_wins( self ) -> None:
        own = { "currency": "USD" , "rates": { "taxi": { "base": 1 , "per_km": 1 , "per_min": 0 , "minimum": 0 } } }
        for start , end in ( ( JFK , MIDTOWN ) , ( MIDTOWN , ( 40.7484 , -73.9857 ) ) ):
            leg = self.taxi( start , end , { "US": own } )
            self.assertEqual( leg.notes , "Your own taxi fare." )
            self.assertEqual( leg.cost.amount , fares.estimate( "taxi" , leg.meters , leg.seconds , "US" , own ).amount )

    def test_overriding_another_mode_leaves_the_city_rate( self ) -> None:
        own = { "currency": "USD" , "rates": { "rideshare": { "base": 1 , "per_km": 1 , "per_min": 0 , "minimum": 0 } } }
        self.assertIn( "meter rate" , self.taxi( MIDTOWN , ( 40.7484 , -73.9857 ) , { "US": own } ).notes )

    def test_rideshare_is_untouched( self ) -> None:
        leg = road.leg( context() , place( MIDTOWN ) , place( ( 40.7484 , -73.9857 ) ) , "rideshare" )
        self.assertEqual( leg.cost.amount , fares.estimate( "rideshare" , leg.meters , leg.seconds , "US" ).amount )
        self.assertNotIn( "meter rate" , leg.notes )

    def test_a_taxi_option_says_where_its_price_came_from( self ) -> None:
        leg = road.leg( context() , place( MIDTOWN ) , place( ( 40.7484 , -73.9857 ) ) , "rideshare" , choices=( "rideshare" , "taxi" ) )
        self.assertIn( "Taxi: Official New York City" , leg.notes )

    def test_a_relabelled_car_leg_carries_the_note( self ) -> None:
        car = road.leg( context() , place( JFK ) , place( MIDTOWN ) , "car" )
        out = road.relabel( context() , car , ( "taxi" , ) )
        self.assertEqual( out.mode , "taxi" )
        self.assertIn( "Official flat fare" , out.notes )


if __name__ == "__main__":
    unittest.main()
