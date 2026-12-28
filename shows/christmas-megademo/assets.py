"""Runs on the Pi: uploads the letter atlases, imports the letters shader. assets.py <folder>"""
import json, sys, urllib.request, urllib.error
from pathlib import Path
B = "http://127.0.0.1:8090"; d = Path(sys.argv[1])
def req(path, data, kind, method):
    r = urllib.request.Request(B + path, data, {"Content-Type": kind}, method=method)
    try: return json.loads(urllib.request.urlopen(r, timeout=30).read())
    except urllib.error.HTTPError as e: sys.exit("%s: %s %s" % (path, e.code, e.read().decode()[:400]))
ids = {n: req("/api/images/demo_%s.png" % n, (d / (n + ".png")).read_bytes(), "image/png", "PUT")["id"] for n in ("xmas", "amiga", "party")}
(d / "ids.json").write_text(json.dumps(ids)); print(ids)
for f, title in (("demo_letters", "Demo Letters"), ("capture_full", "Capture Full")):
    print(str(req("/api/shader/import", json.dumps({"code": (d / (f + ".glsl")).read_text(), "title": title, "author": "KuboShow", "license": "MIT", "overwrite": True}).encode(), "application/json", "POST"))[:300])
