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
- **Address search:** Google by default (Places API (New), with the same Google key as the road engine: yours or the owner's shared one), or OpenStreetMap (Nominatim for addresses, Transitous for stops and stations). Each person picks one under Account, Address search. Without a usable Google key, or when Google fails, searches use OpenStreetMap.
- **Each stretch** between two points is either planned for you, or fixed: pick the mode (tuk-tuk, ferry, hitch...), and optionally how long it takes, what it costs, the currency and whether it is cash.
- **Main ride:** pick train, long-distance bus or ferry and the planner finds the nearest stations of that kind at each end (Huber Heights to Olympia by train: Cincinnati Union Terminal), plans the long ride between them, and plans getting to and from them by everything else: local bus, a ride, a walk.
- **Willing to use:** tick the modes you will take. Rides (taxi, rideshare, tuk-tuk...) default to what is usual where you are.
- **Every way from A to B:** above the results, every departure of every operator for the whole stretch, with its times and where to book it. **Use this** adds one to the ways to go.
- **Results:** each way to go is a card with a timeline of its legs. Open one to see every leg, its times, its fare (estimated where nobody quotes one), links to book or hail it, and:
  - **Book this ride:** the operator's own site (Greyhound, FlixBus, Megabus and OurBus open with the cities and date filled in; from a suburb Greyhound does not serve, with its nearest city), and **Compare all sellers:** Wanderu (U.S.), Rome2Rio and Google Maps, plus Greyhound or FlixBus, and Megabus, on any stretch over 60 km between cities they serve, even when no timetable shows their buses.
  - **All ways to ride this leg:** every bus, train, ferry and flight that covers it, by operator, with its times and booking link, and the ride by road. **Use this** puts one in the trip. It covers the next 24 hours from 6 hours before the planned time (4 hours for legs under 60 km). Flights here are estimates.
  - **Or:** other rides for the same stretch, already priced; one press swaps them in.
  - **Keep this leg:** fixes it and plans the rest of the trip round it.
  - **Replan from here:** starts again from that leg, at its time, for when the bus never came.
- **Get me to the network:** the busiest stops in reach of the start, the ride to each, and "Go via this stop".

Every change can be undone with Ctrl+Z.

### Live status

Rides show **On time**, **7 min late** or **Cancelled** where a live feed has them: Transitous' realtime data for buses, trains and metros that publish it, Amtraker for Amtrak trains leaving within a day and a half, and the flight schedule source for flights. Legs also show their train, bus or flight number, and the operator's fares page when it publishes one.

### Best time to go

The **Best time to go** card plans the same trip from many start times (every 30 minutes to every day, at most 24 times, within 31 days) and lays the departures out on one time line, marking the quickest, cheapest and simplest, each with **Plan this**. Transit is what changes with the time; road times have no traffic and flights are estimates unless a schedule source has a key.

## Saved trips, watching and history

- **Saved trips:** keep a planned trip under a name and open it again later.
- **Watch** a saved trip: it is planned again every day (or as often as you choose, at least every 6 hours) and each check records the best time and cost of each kind of trip, Greyhound and FlixBus fares, flight and Amtrak fares when those sources have keys, and Amtrak delays. **History** shows it all as charts; **Check now** runs one at once.
- **Prices & history:** log a price you saw (any ride: Amtrak, a bus, a flight; there is a **Log a price I saw** button on every timetabled leg) and see a route's **outlook**: typical price, low and high, the price by weeks before departure and by weekday, and a hint (**good price**, **high**, **wait**, or **not enough data** until a group has 8 prices).
- **What I paid:** log fares you really paid (a **Log what I paid** button is on every ride). They build a history per country and ride, and suggest a rate for the Fares & rides screen.
- **Fares & rides:** the rates taxis, tuk-tuks and other rides are estimated from, by country; replace any with what you really pay.

## Where the answers come from

| Source | What | Key |
|---|---|---|
| [Transitous](https://transitous.org) | Timetables worldwide from open GTFS feeds: local bus agencies, metros, Amtrak, Greyhound, FlixBus, ferries, shared scooters and bikes. Also the "ride to the station" first and last miles, and place search. | none |
| HERE Public Transit | More timetables | the HERE key |
| Google Routes (transit) | One more opinion, with fares where Google has them | the Google key |
| OSRM, Valhalla | Road time and line for taxi, rideshare, tuk-tuk, rental car legs | none |
| OpenRouteService, GraphHopper, TomTom, HERE, Mapbox, Google | Road fallback when the free engines fail (`journey.keyed_road_fallback`) | their keys |
| OurAirports (`app/journey/data/airports.csv`) | Airports with scheduled service; flights are estimated from distance, with links to Google Flights, Kayak and Skyscanner | none |
| `app/journey/data/city_rates.yaml` | Official taxi meter rates in 16 cities (New York, London, Paris, Tokyo, Singapore, Sydney...) and official airport flat fares (JFK-Manhattan, CDG and Orly-Paris...), each with its source and the date it was checked. A taxi leg says which rate it used. | none |
| [Amtraker](https://amtraker.com) | Live Amtrak train positions and delays (unofficial, from Amtrak's Track Your Train) | none |
| [SerpApi](https://serpapi.com) Google Flights | Real flight fares and Google's low / typical / high rating for the day. The free plan has 250 searches a month: one search per plan at most, answers reused for 6 hours, and it rests when fewer than 25 are left. | `serpapi` |
| [Travelpayouts](https://www.travelpayouts.com) (Aviasales data) | Flight fares from recent searches, a few days old (free, affiliate sign-up) | `travelpayouts` |
| AeroDataBox (RapidAPI), Aviationstack | Real flight schedules and status: flight numbers and times instead of estimates | `aerodatabox`, `aviationstack` |
| Greyhound / FlixBus shop search | What each Greyhound and FlixBus ride costs (one adult, booking fee included), when few seats are left or it is sold out, and the day's lowest fare for watched trips. Not a documented service, so it can change without notice; switch it off with `journey.coach_fares`. | none |
| Parse.bot amtrak.com API | Amtrak fares for watched trips. Unofficial (it scrapes amtrak.com) and its request format is unverified until tried with a key. | `parsebot` |
| `app/journey/fares.py` | Typical fares for taxis, rideshare, tuk-tuks, moto-taxis, shared taxis and rental cars in about 35 countries (local currency), price tiers elsewhere. Always marked as estimates; override them on the Fares screen. | none |

Settings are under `journey:` and `providers:` in `config/config.yaml` (also the Settings screen).

### API keys from Backroad Route Finder

In Backroad Route Finder, signed in as the owner, download **Your data** (Settings). The file carries your own keys and the shared ones. Then:

```bash
scripts/run.sh manage import-provider-keys --from ~/Downloads/<the export>.json
```

They become this server's shared keys (`provider_keys` in `config/config.yaml`, never committed). Delete the export file afterwards: it holds the keys in plain text.

Or straight from the machine Backroad runs on, with nothing written to disk (`scripts/backroad_keys.py` runs inside Backroad's container and prints its keys as JSON for the importer):

```bash
ssh <backroad host> 'docker exec -i -w /app backroad-route-finder python -' < scripts/backroad_keys.py | scripts/run.sh manage import-provider-keys --from /dev/stdin
```

The schedule and price sources (SerpApi, Travelpayouts, AeroDataBox, Aviationstack, Parse.bot) take their keys on the same Account screen as the road engines, each with a **Test** button.

## How it works

- `app/journey/compose.py`: plans each stretch from every source in parallel, the main-ride and off-network bridges, timing (rides back-scheduled to meet the first timetabled departure), de-duplication and ranking.
- `app/journey/transitous.py`, `here_transit.py`, `google_transit.py`, `flights.py`, `road.py`: one module per source, each turning its answers into `app/journey/model.py`'s legs and itineraries.
- `app/journey/options.py`, `booking.py`: every way to ride one leg (`POST /api/journey/options`), and the booking links for each.
- `app/roads/`: the road engines and their keys (from Backroad Route Finder).
- `app/live/`: the live and price sources (Amtraker, flight schedules, flight, Amtrak, Greyhound and FlixBus fares), keyed like the road engines (`kind: data`).
- `app/journey/watching.py`, `app/models/observations.py`, `watches.py`, `outlook.py`: watched trips, what each check saw, and the price outlook; the `watch-trips` job runs due watches every 30 minutes.
- `app/models/paid_fares.py`, `trips.py`, `fares.py`: what you paid, saved trips, your fare overrides.
- `app/routes/journey.py`, `places.py`: the API (`config/api.md`); every route is also an MCP tool (`plan_journey`, `sweep_journey`, `ways_to_network`, `local_rides`, `search_places`, `resolve_place`, and the trips, watches, observations, paid-fares and fares tools).
- `static/js/plan.js`, `rideoptions.js`, `sweep.js`, `tripmap.js`: the Plan screen, the best-time sweep and the map (Leaflet over OpenStreetMap tiles); `trips.js`, `history.js`, `paid.js`, `fares.js`: the other screens.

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
