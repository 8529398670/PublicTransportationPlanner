"""Clients for outside services that know what is happening now: train runs
(Amtraker), flight schedules and status (AeroDataBox, Aviationstack) and fares
(Travelpayouts, SerpApi Google Flights, Parse.bot's Amtrak API, the Greyhound
and FlixBus shop).

Every function is synchronous, goes through app.journey.geo.get_json, takes the
keys it needs as plain arguments and returns the dataclasses of app/live/types.py.
A function with no usable key for any of its sources returns [] or None.
Keys are the ones app/live/keys.py gives (the data engines of
app/roads/providers/data.py); road routing never asks them.
"""
