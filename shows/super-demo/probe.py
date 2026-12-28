"""Runs on the Pi: probe.py show.json [n ...]: how long the picture stands still when each scene (or scenes n) starts.
The desk's preview takes every 5th frame, so the time between two new previews shows a freeze to about 0.05 s
(the preview itself costs a little frame rate: fps is loop.py's job). Plays up to the boundary and watches it."""
import json, statistics, sys, time, urllib.request
from play import call, B

show = json.load(open(sys.argv[1]))
events = [(e["beat"] * 60 / show["tempo"]["bpm"], e["scene"]) for e in show["performance"]["events"]]
picks = [int(x) for x in sys.argv[2:]] or list(range(1, len(events) + 1))


def preview():
    try:
        return urllib.request.urlopen(B + "/preview.jpg", timeout=10).read()
    except urllib.error.HTTPError:
        return None


call("/api/preview", {"enabled": True})
out = []
for n in picks:
    at, name = events[n - 1]
    start = (at - 4.0) % show["duration"] if n > 1 else show["duration"] - 4.0
    call("/api/transport", {"action": "seek", "position": start})
    call("/api/transport", {"action": "play"})
    t0, last, seen, gaps = time.time(), None, None, []
    while time.time() - t0 < 7.0:
        now, picture = time.time(), preview()
        if picture and picture != last:
            if seen is not None and now - t0 > 1.5:
                gaps.append((now - t0 - 4.0, now - seen))      # seconds from the boundary, gap
            last, seen = picture, now
        time.sleep(.03)
    usual = statistics.median(g for t, g in gaps)
    worst = max((g for t, g in gaps if -.3 < t < 2.5), default=0)
    out.append("%s: %.2f s" % (name, max(0, worst - usual)))
    print(out[-1], "(usual gap %.2f)" % usual, flush=True)
call("/api/preview", {"enabled": False})
