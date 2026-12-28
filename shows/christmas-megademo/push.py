"""Runs on the Pi: push.py show.json [scene ...] saves the show, loads it, launches each scene; frame rates to stderr, previews as JSON to stdout."""
import base64, json, os, sys, time, urllib.request, urllib.error
B, H = "http://127.0.0.1:8090", os.path.expanduser("~/kuboshow-data/shows/")
def call(path, body=None, raw=False):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    try: d = urllib.request.urlopen(r, timeout=20).read()
    except urllib.error.HTTPError as e: sys.exit("%s %s: %s" % (path, e.code, e.read().decode()[:400]))
    return d if raw else json.loads(d)
show = json.load(open(sys.argv[1])); old = json.load(open(H + "Amiga Demo.json")); name = show["name"]
for k in ("outputs", "installation", "quality"):
    if k in old and k not in show: show[k] = old[k]
with open(H + name + ".json.tmp", "w") as f: json.dump(show, f, ensure_ascii=False, indent=1)
os.replace(H + name + ".json.tmp", H + name + ".json"); call("/api/scene", {"action": "auto", "on": False}); call("/api/project", {"action": "load", "name": name}); out = []
try:
    for n in sys.argv[2:] or show["cues"]:
        call("/api/scene", {"action": "launch", "name": n}); time.sleep(2.9); s = call("/api/state"); h = {i["label"]: i["value"] for i in s["health"]["items"]}
        print("%-18s %-8s %-8s err=%s" % (s["scene"]["current"], "%.0f fps" % ((s.get("performance") or {}).get("fps") or 0), h.get("Temperature"), s["render"]["error"]), file=sys.stderr, flush=True)
        call("/api/preview", {"enabled": True}); time.sleep(1.0)
        out.append([n, base64.b64encode(call("/preview.jpg", raw=True)).decode()]); call("/api/preview", {"enabled": False})
finally:
    call("/api/preview", {"enabled": False}); call("/api/scene", {"action": "launch", "name": show["cues"][0]})
json.dump(out, sys.stdout)
