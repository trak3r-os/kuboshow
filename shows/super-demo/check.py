"""Runs on the Pi: check.py show.json [first last]: one preview of each scene (as JSON on stdout) and a rough
frame rate (stderr). loop.py is the measurement that counts. It leaves the show playing from the top."""
import base64, json, statistics, sys, time
from play import call, start, B
import urllib.request

show = json.load(open(sys.argv[1]))
bpm, dur = show["tempo"]["bpm"], show["duration"]
events = [(e["beat"] * 60 / bpm, e["scene"]) for e in show["performance"]["events"]]
ends = [t for t, _ in events[1:]] + [dur]


def say(*text):
    print(*text, file=sys.stderr, flush=True)


def temperature(state):
    return {i["label"]: i["value"] for i in state["health"]["items"]}.get("Temperature")


def sample(table, errors):
    s = call("/api/state")
    fps = (s.get("performance") or {}).get("fps")
    if (s.get("render") or {}).get("error"):
        errors.add("%s: %s" % (s["scene"]["current"], s["render"]["error"]))
    if fps:
        table.setdefault(s["scene"]["current"], []).append(fps)
    return s


table, errors, previews = {}, set(), []
first, last = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1, len(events))
for n in range(first - 1, last):
    at, name = events[n]
    start(at)
    time.sleep(2.5)                              # the transition and the first compile
    upto = time.time() + min(6.0, ends[n] - at - 4.8)      # the preview must come before the next scene
    while time.time() < upto:
        sample(table, errors)
        time.sleep(.4)
    call("/api/preview", {"enabled": True})
    time.sleep(.9)
    previews.append([name, base64.b64encode(urllib.request.urlopen(B + "/preview.jpg", timeout=20).read()).decode()])
    call("/api/preview", {"enabled": False})
    say(name, "done,", temperature(call("/api/state")))
say("%-22s %6s %6s %6s" % ("scene", "min", "median", "n"))
for _, name in events:
    v = table.get(name)
    if v:
        say("%-22s %6.1f %6.1f %6d%s" % (name, min(v), statistics.median(v), len(v), "   SLOW" if statistics.median(v) < 24.5 else ""))
for e in sorted(errors):
    say("ERROR", e)
json.dump(previews, sys.stdout)
start()
