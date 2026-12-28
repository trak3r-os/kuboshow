"""Runs on the Pi: playtest.py show.json: plays the arrangement from a few places and compares the scene on screen and the moving values with show.json."""
import json, sys, time, urllib.request
B = "http://127.0.0.1:8090"
def call(p, b=None): return json.loads(urllib.request.urlopen(urllib.request.Request(B + p, None if b is None else json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=20).read())
show = json.load(open(sys.argv[1])); ev = [(e["beat"] / 2, e["scene"]) for e in show["performance"]["events"]]; dur = show["duration"]; bound = {s["name"]: [b["param"] for b in s.get("bindings", ())] for s in show["scenes"]}
call("/api/scene", {"action": "auto", "on": False}); bad = n = 0; slow = {}; seen = {}
for start, secs in ((20, 14), (207, 20), (dur - 14, 18)):
    call("/api/transport", {"action": "seek", "position": start}); call("/api/transport", {"action": "play"}); time.sleep(.5); end = time.time() + secs
    while time.time() < end:
        s = call("/api/state"); pos = s["position"]; want = [name for t, name in ev if t <= pos][-1]; edge = min(abs(pos - t) for t, _ in ev) < .4; got = s["scene"]["current"]; n += 1
        if got != want and not edge: bad += 1; print("WRONG at %.2f: %s, expected %s" % (pos, got, want))
        if s["render"]["error"]: print("ERROR", got, s["render"]["error"])
        for p in bound.get(got, ()):
            if p in s["values"]: seen.setdefault(got, {}).setdefault(p, []).append(round(s["values"][p], 2))
        slow.setdefault(got, []).append(round(s["performance"]["fps"])); time.sleep(.4)
for name in slow: print("%-30s fps %s  %s" % (name, min(slow[name]), {p: "%.2f..%.2f" % (min(v), max(v)) for p, v in seen.get(name, {}).items()}))
print(n, "samples,", bad, "wrong; playing", call("/api/state")["playing"])
