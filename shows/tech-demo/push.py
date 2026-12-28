"""Runs on the Pi: push.py show.json from to: saves "Under the Hood" (zones go into output 1), checks scenes from..to one by one; previews as JSON on stdout."""
import base64, copy, json, os, sys, time, urllib.request, urllib.error
B, H = "http://127.0.0.1:8090", os.path.expanduser("~/kuboshow-data/shows/")
def call(path, body=None, raw=False):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    try: d = urllib.request.urlopen(r, timeout=20).read()
    except urllib.error.HTTPError as e: sys.exit("%s %s: %s" % (path, e.code, e.read().decode()[:400]))
    return d if raw else json.loads(d)
show = json.load(open(sys.argv[1])); old = json.load(open(H + "Amiga Demo.json")); name = show["name"]
show["outputs"] = copy.deepcopy(old["outputs"]); show["outputs"][0]["zones"] = show.pop("zones")
if "installation" in old: show["installation"] = old["installation"]
with open(H + name + ".json.tmp", "w") as f: json.dump(show, f, ensure_ascii=False, indent=1)
os.replace(H + name + ".json.tmp", H + name + ".json"); call("/api/scene", {"action": "auto", "on": False}); call("/api/project", {"action": "load", "name": name}); out = []
a, b = int(sys.argv[2]), int(sys.argv[3])
for n in show["cues"][a - 1:b]:
    call("/api/scene", {"action": "launch", "name": n}); time.sleep(2.6); s = call("/api/state"); h = {i["label"]: i["value"] for i in s["health"]["items"]}
    print("%-34s %-8s %-8s err=%s" % (s["scene"]["current"], "%.0f fps" % ((s.get("performance") or {}).get("fps") or 0), h.get("Temperature"), s["render"]["error"]), file=sys.stderr, flush=True)
    call("/api/preview", {"enabled": True}); time.sleep(.9); out.append([n, base64.b64encode(call("/preview.jpg", raw=True)).decode()]); call("/api/preview", {"enabled": False})
json.dump(out, sys.stdout)
