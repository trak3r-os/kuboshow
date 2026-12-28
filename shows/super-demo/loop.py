"""Runs on the Pi: loop.py show.json [loops]: loads the show, presses plain Play and lets it run in real time.
Frame rate of every scene and every stall, from the desk's own log (a "Rendered" line about every 2 s).
A stall = time of a log window that its frames do not explain at the usual rate of that scene. Leaves it playing."""
import json, statistics, subprocess, sys, time
from play import call

show = json.load(open(sys.argv[1]))
loops = int(sys.argv[2]) if len(sys.argv) > 2 else 2
bpm, dur = show["tempo"]["bpm"], show["duration"]
events = [(e["beat"] * 60 / bpm, e["scene"]) for e in show["performance"]["events"]]
names = [n for _, n in events]


def scene_at(position):
    return ([n for t, n in events if t <= position] or [names[-1]])[-1]


call("/api/project", {"action": "load", "name": show["name"]})
time.sleep(3)
call("/api/scene", {"action": "auto", "on": False})
call("/api/transport", {"action": "play"})
t0 = time.time()
errors, wrong = set(), 0
while time.time() - t0 < loops * dur + 2:
    time.sleep(5)
    s = call("/api/state")
    at = s["position"]
    if s["render"].get("error"):
        errors.add("%s: %s" % (s["scene"]["current"], s["render"]["error"]))
    if s["scene"]["current"] != scene_at(at) and min(abs(at - t) for t, _ in events) > .5:
        wrong += 1
log = subprocess.run(["journalctl", "-u", "kuboshow", "--no-pager", "-o", "short-unix", "--since", "@%d" % (t0 - 4)],
                     capture_output=True, text=True).stdout.splitlines()
windows, prev = [], None          # (loop, scene, frames, seconds, position)
for line in log:
    if "Rendered" not in line:
        continue
    w = line.split(); i = w.index("Rendered")
    stamp, n, up = float(w[0]), int(w[i + 1]), float(w[i + 4])
    if prev:
        dt = up - prev[1]
        mid = stamp - dt / 2 - t0
        if 0 <= mid < loops * dur:
            windows.append((int(mid // dur) + 1, scene_at(mid % dur), n - prev[0], dt, mid % dur))
    prev = n, up
print("%-22s %s" % ("scene", "  ".join("loop %d" % k for k in range(1, loops + 1))))
usual = {}
for name in names:
    row = []
    for k in range(1, loops + 1):
        v = [(n, dt) for l, s, n, dt, _ in windows if l == k and s == name]
        row.append(sum(n for n, _ in v) / sum(dt for _, dt in v) if v else 0)
    usual[name] = statistics.median([n / dt for _, s, n, dt, _ in windows if s == name] or [30])
    print("%-22s %s%s" % (name, "  ".join("%6.1f" % f for f in row), "   LOW" if min(row) < 27 else ""))
for k in range(1, loops + 1):
    stalls = ["%.1f s in %s at %.0f" % (dt - n / usual[s], s, p) for l, s, n, dt, p in windows
              if l == k and dt - n / usual[s] > .45]
    print("loop %d stalls: %s" % (k, ", ".join(stalls) or "none"))
print("samples in the wrong scene:", wrong, " errors:", "; ".join(sorted(errors)) or "none")
health = {i["label"]: i["value"] for i in call("/api/state")["health"]["items"]}
print("temperature:", health.get("Temperature"), " memory:", health.get("Memory"))
