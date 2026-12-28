"""Runs where the desk runs: check.py <show.json> [name ...]: launches each scene of the loaded show as the Amiga
does, saves a preview of it past its opening (as JSON on stdout) and a rough frame rate (stderr)."""
import base64
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request

B = os.environ.get("KUBOSHOW_URL", "http://127.0.0.1:8090")


def call(path, body=None):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(r, timeout=40).read())
    except urllib.error.HTTPError as e:
        sys.exit("%s %s: %s" % (path, e.code, e.read().decode()[:400]))


show = json.load(open(sys.argv[1]))
call("/api/project", {"action": "load", "name": show["name"]})
call("/api/scene", {"action": "auto", "on": False})
previews, errors, low = [], set(), []
for s in show["scenes"]:
    name = s["name"]
    if sys.argv[2:] and name not in sys.argv[2:]:
        continue
    opening = s["layers"][0]["params"].get("mando3", 0) * 40 if s["layers"][0]["shader"] not in ("user_aa_bookend", "user_aa_wall") else 0
    call("/api/scene", {"action": "launch", "name": name})
    time.sleep(min(opening, 40) + 4)
    rates = []
    for _ in range(8):
        state = call("/api/state")
        fps = (state.get("performance") or {}).get("fps")
        if fps:
            rates.append(fps)
        if (state.get("render") or {}).get("error"):
            errors.add("%s: %s" % (name, state["render"]["error"]))
        time.sleep(.5)
    call("/api/preview", {"enabled": True})
    for _ in range(20):                                 # 404 until the first picture is ready
        time.sleep(.6)
        try:
            previews.append([name, base64.b64encode(urllib.request.urlopen(B + "/preview.jpg", timeout=20).read()).decode()])
            break
        except urllib.error.HTTPError:
            pass
    call("/api/preview", {"enabled": False})
    median, worst = (statistics.median(rates), min(rates)) if rates else (0, 0)
    print("%-22s %5.1f fps (lowest %.1f)%s" % (name, median, worst, "   SLOW" if median < 27 else ""), file=sys.stderr, flush=True)
for e in sorted(errors):
    print("ERROR", e, file=sys.stderr)
print("errors:", len(errors), file=sys.stderr)
json.dump(previews, sys.stdout)
