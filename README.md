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
