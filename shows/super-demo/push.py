"""Runs on the Pi: push.py show.json: saves "Super Demo" with the outputs of "Amiga Demo" (the projector mapping;
zones are left out), checks the clips are there and loads it. It does not start it: that is play.py."""
import copy, json, os, sys, urllib.request, urllib.error

B = os.environ.get("KUBOSHOW_URL", "http://127.0.0.1:8090")
DATA = os.path.expanduser("~/kuboshow-data/")


def call(path, body=None):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(r, timeout=30).read())
    except urllib.error.HTTPError as e:
        sys.exit("%s %s: %s" % (path, e.code, e.read().decode()[:400]))


show = json.load(open(sys.argv[1]))
name = show["name"]
clips = sorted({l["params"]["clip"] for s in show["scenes"] for l in s["layers"] if l["params"].get("clip")})
missing = [c for c in clips if not os.path.isfile(DATA + "media/" + c)]
if missing:
    sys.exit("clips missing in %smedia: %s" % (DATA, missing))
path = DATA + "shows/Amiga Demo.json"
old = json.load(open(path)) if os.path.isfile(path) else {}
show["outputs"] = copy.deepcopy(old.get("outputs") or call("/api/state")["show"].get("outputs") or [{}])      # no mapping to keep: a plain output
for output in show["outputs"]:
    output["zones"] = []                      # any zone, even without acts, is work the show does not need
if "installation" in old:
    show["installation"] = old["installation"]
target = DATA + "shows/" + name + ".json"
with open(target + ".tmp", "w") as f:
    json.dump(show, f, ensure_ascii=False, indent=1)
os.replace(target + ".tmp", target)
before = call("/api/state")
print("was showing:", before.get("name"), "/", before["scene"]["current"], file=sys.stderr)
call("/api/scene", {"action": "auto", "on": False})
call("/api/project", {"action": "load", "name": name})
state = call("/api/state")
print("loaded", name, "-", len(clips), "clips found, error:", (state.get("render") or {}).get("error"), file=sys.stderr)
