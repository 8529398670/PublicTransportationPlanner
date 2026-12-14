# Public Transportation Planner

Door-to-door trip planning by any means: trains, buses, coaches, metros, trams, ferries, flights, taxis, rideshare, tuk-tuks, moto-taxis, shared taxis, rental cars, scooters, bikes and walking. When a leg is informal ("tuk-tuk to the bus station, cash"), you set it and the planner plans the rest around it. When you are off the network, it finds the quickest way back onto it.

## Running it

```bash
scripts/run.sh            # starts the server (creates .venv the first time)
scripts/login.sh          # a login link for the owner
```

Then open **Plan a trip** (the first screen).

## The Plan screen

- **Where:** a start, a destination, and any stops between. Type a name (places, stops and stations worldwide), `lat, lon`, or paste a Google or Apple Maps link; or tap the map; or use your location.
- **Each stretch** between two points is either planned for you, or fixed: pick the mode (tuk-tuk, ferry, hitch...), and optionally how long it takes, what it costs, the currency and whether it is cash.
- **Main ride:** pick train, long-distance bus or ferry and the planner finds the nearest stations of that kind at each end (Huber Heights to Olympia by train: Cincinnati Union Terminal), plans the long ride between them, and plans getting to and from them by everything else: local bus, a ride, a walk.
- **Willing to use:** tick the modes you will take. Rides (taxi, rideshare, tuk-tuk...) default to what is usual where you are.
- **Results:** each way to go is a card with a timeline of its legs. Open one to see every leg, its times, its fare (estimated where nobody quotes one), links to book or hail it, and:
  - **Or:** other rides for the same stretch, already priced; one press swaps them in.
  - **Keep this leg:** fixes it and plans the rest of the trip round it.
  - **Replan from here:** starts again from that leg, at its time, for when the bus never came.
- **Get me to the network:** the busiest stops in reach of the start, the ride to each, and "Go via this stop".

Every change can be undone with Ctrl+Z.

## Where the answers come from

| Source | What | Key |
|---|---|---|
| [Transitous](https://transitous.org) | Timetables worldwide from open GTFS feeds: local bus agencies, metros, Amtrak, Greyhound, FlixBus, ferries, shared scooters and bikes. Also the "ride to the station" first and last miles, and place search. | none |
| HERE Public Transit | More timetables | the HERE key |
| Google Routes (transit) | One more opinion, with fares where Google has them | the Google key |
| OSRM, Valhalla | Road time and line for taxi, rideshare, tuk-tuk, rental car legs | none |
| OpenRouteService, GraphHopper, TomTom, HERE, Mapbox, Google | Road fallback when the free engines fail (`journey.keyed_road_fallback`) | their keys |
| OurAirports (`app/journey/data/airports.csv`) | Airports with scheduled service; flights are estimated from distance, with links to Google Flights, Kayak and Skyscanner | none |
| `app/journey/fares.py` | Typical fares for taxis, rideshare, tuk-tuks, moto-taxis, shared taxis and rental cars in about 35 countries (local currency), price tiers elsewhere. Always marked as estimates; override them on the Fares screen. | none |

Settings are under `journey:` and `providers:` in `config/config.yaml` (also the Settings screen).

### API keys from Backroad Route Finder

In Backroad Route Finder, signed in as the owner, download **Your data** (Settings). The file carries your own keys and the shared ones. Then:

```bash
scripts/run.sh manage import-provider-keys --from ~/Downloads/<the export>.json
```

They become this server's shared keys (`provider_keys` in `config/config.yaml`, never committed). Delete the export file afterwards: it holds the keys in plain text.

## How it works

- `app/journey/compose.py`: plans each stretch from every source in parallel, the main-ride and off-network bridges, timing (rides back-scheduled to meet the first timetabled departure), de-duplication and ranking.
- `app/journey/transitous.py`, `here_transit.py`, `google_transit.py`, `flights.py`, `road.py`: one module per source, each turning its answers into `app/journey/model.py`'s legs and itineraries.
- `app/roads/`: the road engines and their keys (from Backroad Route Finder).
- `app/routes/journey.py`, `places.py`: the API (`config/api.md`); every route is also an MCP tool (`plan_journey`, `ways_to_network`, `local_rides`, `search_places`, `resolve_place`).
- `static/js/plan.js`, `tripmap.js`: the Plan screen and its map (Leaflet over OpenStreetMap tiles).

Built from the python-webserver template: sign-in by login link, optional passwords and two-factor, everything stored encrypted in SQLite.

## Further reading

Background for finding agencies, checking coverage and understanding the kinds of rides the planner deals with.

### The data formats

- [google/transit](https://github.com/google/transit): the GTFS specification repository. GTFS (General Transit Feed Specification) is the open format almost every agency uses to publish its stops, routes and timetables; Transitous, Google and most trip planners read it. The repo holds the static spec (`gtfs/`) and GTFS Realtime (`gtfs-realtime/`) for live arrivals, delays and alerts.
- [gtfs.org](https://gtfs.org): the same specification as readable docs, with best practices and examples.
- [GBFS](https://github.com/MobilityData/gbfs): the General Bikeshare Feed Specification, for shared bikes and scooters; `systems.csv` there lists the public feeds.
- [Wikipedia: GTFS](https://en.wikipedia.org/wiki/GTFS)

### Where feeds are listed

- [Mobility Database](https://mobilitydatabase.org): the catalog of GTFS, GTFS Realtime and GBFS feeds worldwide (replaces OpenMobilityData / TransitFeeds).
- [Transitland](https://www.transit.land): another feed catalog, with operator and route browsing.
- [Transitous](https://transitous.org): the open, worldwide planner this app queries; its feed list shows which regions are covered.
- [National Transit Database](https://www.transit.dot.gov/ntd): every U.S. agency that takes federal money, with ridership and modes.
- [BTS National Transit Map](https://www.bts.gov/national-transit-map): U.S. stops and routes in one dataset.
- [OurAirports data](https://ourairports.com/data/): the source of `app/journey/data/airports.csv`.
- [awesome-transit](https://github.com/MobilityData/awesome-transit): a long list of transit data, APIs and tools.
- [transport-apis](https://github.com/public-transport/transport-apis): known public-transport APIs by region.
- [OpenStreetMap wiki: Public transport](https://wiki.openstreetmap.org/wiki/Public_transport): how stops and routes are mapped in OSM.

### United States and North America (Wikipedia)

- [List of United States local bus agencies](https://en.wikipedia.org/wiki/List_of_United_States_local_bus_agencies)
- [Intercity buses in the United States](https://en.wikipedia.org/wiki/Intercity_buses_in_the_United_States) ([Greyhound Lines](https://en.wikipedia.org/wiki/Greyhound_Lines), [FlixBus](https://en.wikipedia.org/wiki/FlixBus))
- [List of Amtrak routes](https://en.wikipedia.org/wiki/List_of_Amtrak_routes), [List of Amtrak stations](https://en.wikipedia.org/wiki/List_of_Amtrak_stations), [Amtrak Thruway](https://en.wikipedia.org/wiki/Amtrak_Thruway) (the connecting buses)
- [List of United States rapid transit systems](https://en.wikipedia.org/wiki/List_of_United_States_rapid_transit_systems)
- [List of United States light rail systems](https://en.wikipedia.org/wiki/List_of_United_States_light_rail_systems)
- [List of United States commuter rail systems](https://en.wikipedia.org/wiki/List_of_United_States_commuter_rail_systems)
- [List of streetcar systems in the United States](https://en.wikipedia.org/wiki/List_of_streetcar_systems_in_the_United_States)
- [List of bus rapid transit systems in North America](https://en.wikipedia.org/wiki/List_of_bus_rapid_transit_systems_in_North_America)
- [List of North American rapid transit systems](https://en.wikipedia.org/wiki/List_of_North_American_rapid_transit_systems), [List of North American light rail systems](https://en.wikipedia.org/wiki/List_of_North_American_light_rail_systems)
- [List of public transit authorities in Canada](https://en.wikipedia.org/wiki/List_of_public_transit_authorities_in_Canada)
- [List of airports in the United States](https://en.wikipedia.org/wiki/List_of_airports_in_the_United_States)
- [Public transportation in the United States](https://en.wikipedia.org/wiki/Public_transportation_in_the_United_States)

### Worldwide (Wikipedia)

- [List of metro systems](https://en.wikipedia.org/wiki/List_of_metro_systems)
- [List of suburban and commuter rail systems](https://en.wikipedia.org/wiki/List_of_suburban_and_commuter_rail_systems)
- [List of high-speed railway lines](https://en.wikipedia.org/wiki/List_of_high-speed_railway_lines)
- [List of tram and light rail transit systems](https://en.wikipedia.org/wiki/List_of_tram_and_light_rail_transit_systems)
- [Lists of bus rapid transit systems](https://en.wikipedia.org/wiki/Lists_of_bus_rapid_transit_systems)
- [List of trolleybus systems](https://en.wikipedia.org/wiki/List_of_trolleybus_systems)
- [List of bus operating companies](https://en.wikipedia.org/wiki/List_of_bus_operating_companies)
- [List of ferry operators](https://en.wikipedia.org/wiki/List_of_ferry_operators)
- [List of monorail systems](https://en.wikipedia.org/wiki/List_of_monorail_systems), [List of airport people mover systems](https://en.wikipedia.org/wiki/List_of_airport_people_mover_systems)
- [List of funicular railways](https://en.wikipedia.org/wiki/List_of_funicular_railways), [List of gondola lifts](https://en.wikipedia.org/wiki/List_of_gondola_lifts)
- [List of bicycle-sharing systems](https://en.wikipedia.org/wiki/List_of_bicycle-sharing_systems)
- [List of public transport smart cards](https://en.wikipedia.org/wiki/List_of_public_transport_smart_cards)

### Informal and on-demand rides (Wikipedia)

The legs the timetables don't cover, and the reason fixed legs exist.

- [Share taxi](https://en.wikipedia.org/wiki/Share_taxi) (covers tro-tros and similar), [Marshrutka](https://en.wikipedia.org/wiki/Marshrutka), [Matatu](https://en.wikipedia.org/wiki/Matatu), [Dolmuş](https://en.wikipedia.org/wiki/Dolmu%C5%9F), [Colectivo](https://en.wikipedia.org/wiki/Colectivo), [Jeepney](https://en.wikipedia.org/wiki/Jeepney), [Songthaew](https://en.wikipedia.org/wiki/Songthaew)
- [Auto rickshaw](https://en.wikipedia.org/wiki/Auto_rickshaw), [Motorcycle taxi](https://en.wikipedia.org/wiki/Motorcycle_taxi)
- [Paratransit](https://en.wikipedia.org/wiki/Paratransit), [Demand-responsive transport](https://en.wikipedia.org/wiki/Demand-responsive_transport), [Microtransit](https://en.wikipedia.org/wiki/Microtransit)
- [Last mile (transportation)](https://en.wikipedia.org/wiki/Last_mile_(transportation)), [Transit desert](https://en.wikipedia.org/wiki/Transit_desert), [Park and ride](https://en.wikipedia.org/wiki/Park_and_ride)
- [Journey planner](https://en.wikipedia.org/wiki/Journey_planner), [Multimodal transport](https://en.wikipedia.org/wiki/Multimodal_transport), [Mobility as a service](https://en.wikipedia.org/wiki/Mobility_as_a_service)

### Travel guides

- [Wikivoyage](https://en.wikivoyage.org): each destination's "Get in" and "Get around" sections describe the local buses, shared taxis and their prices. See also [Bus travel](https://en.wikivoyage.org/wiki/Bus_travel) and [Rail travel in the United States](https://en.wikivoyage.org/wiki/Rail_travel_in_the_United_States).
- [The Man in Seat 61](https://www.seat61.com): train travel country by country, with how to book.
