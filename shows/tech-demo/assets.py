"""Runs on the Pi: uploads the caption pictures (only new ones) and imports the tech shaders. assets.py <folder>"""
import json, sys, urllib.request, urllib.error
from pathlib import Path
B = "http://127.0.0.1:8090"; d = Path(sys.argv[1])
def req(path, data, kind, method):
    r = urllib.request.Request(B + path, data, {"Content-Type": kind}, method=method)
    try: return json.loads(urllib.request.urlopen(r, timeout=30).read())
    except urllib.error.HTTPError as e: sys.exit("%s: %s %s" % (path, e.code, e.read().decode()[:400]))
ids, before = {}, json.loads((d / "ids.json").read_text()) if (d / "ids.json").exists() else {}
for ident in before.values():      # our own previous captions; the desk holds 96 pictures at most
    try: req("/api/images/delete", json.dumps({"id": ident}).encode(), "application/json", "POST")
    except SystemExit as e: print("not deleted:", e, file=sys.stderr)
for f in sorted(d.glob("shaders/*.glsl")):
    out = req("/api/shader/import", json.dumps({"code": f.read_text(), "title": f.stem.replace("_", " ").title(), "author": "KuboShow", "license": "MIT", "overwrite": True}).encode(), "application/json", "POST"); print(out["id"], out["message"], out["notes"], file=sys.stderr)
for f in sorted(d.glob("cards/*.png")): ids[f.stem] = req("/api/images/%s" % f.name, f.read_bytes(), "image/png", "PUT")["id"]
(d / "ids.json").write_text(json.dumps(ids)); print(len(ids), "captions", file=sys.stderr)
