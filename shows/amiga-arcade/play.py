"""play.py [http://desk:8090] [stop]: "Amiga Arcade Recorded" from the top (the live show is run by the Amiga)."""
import json
import os
import sys
import urllib.request

args = sys.argv[1:]
B = next((a for a in args if a.startswith("http")), os.environ.get("KUBOSHOW_URL", "http://127.0.0.1:8090"))


def call(path, body=None):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=40).read())


if "stop" in args:
    call("/api/transport", {"action": "stop"})
    print("stopped")
else:
    call("/api/scene", {"action": "auto", "on": False})
    call("/api/project", {"action": "load", "name": "Amiga Arcade Recorded"})
    call("/api/transport", {"action": "stop"})
    call("/api/transport", {"action": "play"})
    print("playing")
