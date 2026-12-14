"""Links out to where a leg can actually be booked or hailed."""
from __future__ import annotations

import urllib.parse

from app.journey.model import Link , Place


def rideshare( app: str , origin: Place , destination: Place ) -> Link | None:
    """A link that opens the app (or its site) with the trip filled in where
    the app supports that, else its home page."""
    if app == "Uber":
        params = {
            "action": "setPickup" ,
            "pickup[latitude]": f"{origin.lat:.6f}" , "pickup[longitude]": f"{origin.lon:.6f}" , "pickup[nickname]": origin.name[ :60 ] ,
            "dropoff[latitude]": f"{destination.lat:.6f}" , "dropoff[longitude]": f"{destination.lon:.6f}" ,
            "dropoff[nickname]": destination.name[ :60 ] ,
        }
        return Link( "Uber" , "https://m.uber.com/ul/?" + urllib.parse.urlencode( params ) )
    if app == "Lyft":
        params = {
            "id": "lyft" ,
            "pickup[latitude]": f"{origin.lat:.6f}" , "pickup[longitude]": f"{origin.lon:.6f}" ,
            "destination[latitude]": f"{destination.lat:.6f}" , "destination[longitude]": f"{destination.lon:.6f}" ,
        }
        return Link( "Lyft" , "https://lyft.com/ride?" + urllib.parse.urlencode( params ) )
    homes = {
        "Grab": "https://www.grab.com/" , "Bolt": "https://bolt.eu/" , "Gojek": "https://www.gojek.com/" ,
        "DiDi": "https://web.didiglobal.com/" , "Careem": "https://www.careem.com/" , "inDrive": "https://indrive.com/" ,
        "Ola": "https://www.olacabs.com/" , "Rapido": "https://www.rapido.bike/" , "FreeNow": "https://www.free-now.com/" ,
        "Cabify": "https://cabify.com/" , "99": "https://99app.com/" , "PickMe": "https://pickme.lk/" ,
        "PassApp": "https://www.passapptaxis.com/" , "Pathao": "https://pathao.com/" , "LINE MAN": "https://lineman.line.me/" ,
        "Angkas": "https://angkas.com/" , "Maxim": "https://taximaxim.com/" , "Little": "https://little.africa/" ,
    }
    url = homes.get( app )
    return Link( app , url ) if url else None


def maps_directions( origin: Place , destination: Place , travel: str = "driving" ) -> Link:
    """OpenStreetMap directions between two points, for a leg no app books."""
    engine = { "driving": "fossgis_osrm_car" , "walking": "fossgis_osrm_foot" , "cycling": "fossgis_osrm_bike" }.get( travel , "fossgis_osrm_car" )
    route = f"{origin.lat:.5f},{origin.lon:.5f};{destination.lat:.5f},{destination.lon:.5f}"
    return Link( "OpenStreetMap" , f"https://www.openstreetmap.org/directions?engine={engine}&route={urllib.parse.quote( route )}" )


def flights( from_code: str , to_code: str , day: str ) -> list[ Link ]:
    """Search pages for a flight between two airports on a day (YYYY-MM-DD)."""
    compact = day[ 2: ].replace( "-" , "" )
    return [
        Link( "Google Flights" , "https://www.google.com/travel/flights?" + urllib.parse.urlencode( { "q": f"Flights from {from_code} to {to_code} on {day} one way" } ) ) ,
        Link( "Kayak" , f"https://www.kayak.com/flights/{from_code}-{to_code}/{day}" ) ,
        Link( "Skyscanner" , f"https://www.skyscanner.com/transport/flights/{from_code.lower()}/{to_code.lower()}/{compact}/" ) ,
    ]


def rental_cars( place: Place , day: str ) -> list[ Link ]:
    return [
        Link( "Kayak cars" , "https://www.kayak.com/cars" ) ,
        Link( "Rentalcars.com" , "https://www.rentalcars.com/" ) ,
    ]


def ferries( origin: Place , destination: Place ) -> list[ Link ]:
    query = urllib.parse.quote( f"ferry {origin.name} to {destination.name}" )
    return [
        Link( "Direct Ferries" , "https://www.directferries.com/" ) ,
        Link( "Ferryhopper" , "https://www.ferryhopper.com/" ) ,
        Link( "12Go" , f"https://12go.asia/en/travel?q={query}" ) ,
    ]
