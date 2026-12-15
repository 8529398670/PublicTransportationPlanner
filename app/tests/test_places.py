"""Place search: each person's choice of Google or OpenStreetMap, addresses
not buried under Transitous' loose matches, and the fallback when Google
fails. The services are mocked."""
from __future__ import annotations

import unittest
from unittest import mock

from app.models import provider_keys
from app.places import geocode , google
from app.roads.providers import ProviderError
from app.routes import places
from app.tests.route_support import RoutesTestCase

ADDRESS = "/api/places/search?q=350%205th%20Ave"
LOOSE = { "name": "New 5th Ave. Nails" , "type": "PLACE" , "lat": 40.6 , "lon": -74.0 , "areas": [] }
STATION = { "name": "Penn Station" , "type": "STOP" , "lat": 40.75 , "lon": -73.99 , "areas": [] }
EMPIRE = geocode.Place( name="350, 5th Avenue, New York" , lat=40.7484 , lon=-73.9857 )
GOOGLE = { "places": [ { "id": "abcdefghijkl" , "displayName": { "text": "Empire State Building" } , "formattedAddress": "350 5th Ave, New York" ,
                         "location": { "latitude": 40.7484 , "longitude": -73.9857 } , "types": [ "premise" ] } ] }
TYPED = { "suggestions": [ { "placePrediction": { "placeId": "abcdefghijkl" , "text": { "text": "350 5th Ave, New York" } ,
                                                 "structuredFormat": { "mainText": { "text": "350 5th Ave" } } , "types": [ "street_address" ] } } ] }


class PlaceSearch( RoutesTestCase ):
    def setUp( self ) -> None:
        super().setUp()
        self.transitous = self.patch( places.transitous , "geocode" , return_value=[ LOOSE ] )
        self.nominatim = self.patch( geocode , "search" , return_value=[ EMPIRE ] )
        self.google = self.patch( google , "request_json" , return_value=GOOGLE )

    def patch( self , target: object , name: str , **kwargs: object ) -> mock.Mock:
        patcher = mock.patch.object( target , name , **kwargs )
        self.addCleanup( patcher.stop )
        return patcher.start()

    def give_key( self ) -> None:
        provider_keys.set_user_key( self.store , self.user.id , "google" , "test-google-key" )

    def ask( self , path: str ) -> dict:
        status , reply = self.call( "GET" , path , cookie=self.user_cookie )
        self.assertEqual( status , 200 , reply )
        return reply

    def post( self , path: str , body: dict ) -> dict:
        status , reply = self.call( "POST" , path , cookie=self.user_cookie , body={ **body , "csrf_token": self.csrf( self.user_cookie ) } )
        self.assertEqual( status , 200 , reply )
        return reply

    def test_without_a_key_an_address_is_nominatims( self ) -> None:
        found = self.ask( ADDRESS )[ "places" ]
        self.assertEqual( [ p[ "name" ] for p in found ] , [ "350 5th Avenue" ] )
        self.google.assert_not_called()
        self.assertEqual( self.ask( "/api/account/place-search" ) , { "source": "google" , "using": "osm" } )

    def test_a_name_is_transitous( self ) -> None:
        self.transitous.return_value = [ STATION , STATION ]
        self.assertEqual( [ p[ "name" ] for p in self.ask( "/api/places/search?q=penn%20station" )[ "places" ] ] , [ "Penn Station" ] )
        self.nominatim.assert_not_called()

    def test_google_is_the_default_with_a_key( self ) -> None:
        self.give_key()
        self.assertEqual( self.ask( ADDRESS )[ "places" ][ 0 ][ "name" ] , "Empire State Building" )
        self.nominatim.assert_not_called()
        self.assertEqual( self.ask( "/api/account/place-search" )[ "using" ] , "google" )

    def test_choosing_osm_never_asks_google( self ) -> None:
        self.give_key()
        self.assertEqual( self.post( "/api/account/place-search" , { "source": "osm" } ) , { "source": "osm" , "using": "osm" } )
        self.ask( ADDRESS )
        self.ask( "/api/places/suggest?q=350%205th" )
        self.post( "/api/places/resolve" , { "text": "350 5th Ave" , "place_id": "abcdefghijkl" } )
        self.google.assert_not_called()

    def test_google_failing_falls_back( self ) -> None:
        self.give_key()
        self.google.side_effect = ProviderError( "HTTP 403: refused" )
        self.assertEqual( self.ask( ADDRESS )[ "places" ][ 0 ][ "name" ] , "350 5th Avenue" )
        self.assertEqual( self.ask( "/api/places/suggest?q=350%205th" )[ "source" ] , "osm" )

    def test_suggestion_then_its_point( self ) -> None:
        self.give_key()
        self.google.return_value = TYPED
        reply = self.ask( "/api/places/suggest?q=350%205th" )
        self.assertEqual( reply[ "source" ] , "google" )
        picked = reply[ "places" ][ 0 ]
        self.assertEqual( ( picked[ "name" ] , picked[ "kind" ] , picked[ "lat" ] ) , ( "350 5th Ave" , "address" , None ) )
        self.google.return_value = { "formattedAddress": "350 5th Ave, New York" , "location": { "latitude": 40.7484 , "longitude": -73.9857 } }
        spot = self.post( "/api/places/resolve" , { "text": picked[ "label" ] , "place_id": picked[ "place_id" ] } )
        self.assertEqual( ( spot[ "lat" ] , spot[ "lon" ] ) , ( 40.7484 , -73.9857 ) )

    def test_entered_text_is_the_first_suggestion( self ) -> None:
        self.give_key()
        self.google.side_effect = [ TYPED , { "location": { "latitude": 40.7484 , "longitude": -73.9857 } } ]
        spot = self.post( "/api/places/resolve" , { "text": "350 5th ave" } )
        self.assertEqual( ( spot[ "label" ] , spot[ "lat" ] ) , ( "350 5th Ave, New York" , 40.7484 ) )

    def test_osm_typing_never_asks_nominatim( self ) -> None:
        reply = self.ask( "/api/places/suggest?q=350%205th" )
        self.assertEqual( reply , { "source": "osm" , "places": [] } )
        self.nominatim.assert_not_called()


if __name__ == "__main__":
    unittest.main()
