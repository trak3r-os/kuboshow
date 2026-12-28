"""Starts the loaded Super Demo from the top: play.py [http://pi:8090] [stop].

The same as Stop and then Play on the desk: nothing in the show depends on the phase of the beat clock."""
import json, os, sys, urllib.request

args = sys.argv[1:]
B = next((a for a in args if a.startswith("http")), os.environ.get("KUBOSHOW_URL", "http://127.0.0.1:8090"))


def call(path, body=None):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=40).read())


def start(position=0.0):
    call("/api/scene", {"action": "auto", "on": False})
    call("/api/transport", {"action": "stop"})
    if position:
        call("/api/transport", {"action": "seek", "position": position})
    call("/api/transport", {"action": "play"})


if __name__ == "__main__":
    if "stop" in args:
        call("/api/transport", {"action": "stop"})
    else:
        start()
    print("playing" if "stop" not in args else "stopped")
