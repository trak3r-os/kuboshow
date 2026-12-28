"""Runs on the Pi: go.py "Show Name" [seconds]: loads a saved show and cycles its scenes."""
import json, sys, time, urllib.request
B = "http://127.0.0.1:8090"
def call(path, body=None):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"}); return json.loads(urllib.request.urlopen(r, timeout=20).read())
call("/api/project", {"action": "load", "name": sys.argv[1]}); cues = call("/api/state")["show"]["cues"]
call("/api/scene", {"action": "launch", "name": cues[0]}); call("/api/scene", {"action": "auto", "on": True, "unit": "seconds", "interval": int((sys.argv[2:] or [15])[0])})
time.sleep(2); s = call("/api/state"); print(s["show"]["name"], "|", s["scene"]["current"], "| auto", s["scene"]["auto"]["on"], "| error", s["render"]["error"])
