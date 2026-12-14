"""Print Backroad Route Finder's API keys as JSON ({"engine": "key", ...}) on
stdout, for `manage import-provider-keys --from /dev/stdin` to read.

Runs INSIDE Backroad's container, fed on stdin, e.g.:

  ssh 7291HPEliteDesk 'docker exec -i -w /app backroad-route-finder python -' < scripts/backroad_keys.py \
    | scripts/run.sh manage import-provider-keys --from /dev/stdin

It takes the owner's own keys, then the shared keys over them (config.yaml's
win). Nothing is written anywhere; the keys only travel down the pipe.
"""
import json
import sys

out = sys.stdout
sys.stdout = sys.stderr   # anything Backroad prints while opening goes to stderr, not into the JSON

from app.core import config , instances  # noqa: E402
from app.models import provider_keys , users  # noqa: E402

cfg = config.load()
manager = instances.Manager.open( cfg )
keys = {}
try:
    iid = manager.only()
    store , release = manager.acquire( iid ) if iid else ( None , lambda: None )
    try:
        owner = users.get_owner_id( manager.control )
        if owner is not None:
            keys.update( provider_keys.get_user_keys( manager.control , owner ) )
        keys.update( provider_keys.get_all( manager.control , cfg.file , store ) )
    finally:
        release()
finally:
    manager.close()

print( f"found keys for: {', '.join( sorted( keys ) ) or 'none'}" , file=sys.stderr )
json.dump( keys , out )
