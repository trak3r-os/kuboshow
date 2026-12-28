"""Runs where the desk runs: imports the aa_* shaders and uploads the pictures, then writes ids.json.

    python3 assets.py <folder>
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

B = os.environ.get("KUBOSHOW_URL", "http://127.0.0.1:8090")
d = Path(sys.argv[1])


def req(path, data, kind="application/json", method="POST", soft=False):
    r = urllib.request.Request(B + path, data, {"Content-Type": kind}, method=method)
    try:
        return json.loads(urllib.request.urlopen(r, timeout=60).read())
    except urllib.error.HTTPError as e:
        message = "%s: %s %s" % (path, e.code, e.read().decode()[:400])
        if soft:
            print("skipped", message, file=sys.stderr)
        else:
            sys.exit(message)


for f in sorted(d.glob("shaders/aa_*.glsl")):
    out = req("/api/shader/import", json.dumps({"code": f.read_text(), "title": f.stem.replace("_", " ").title(),
                                                "author": "KuboShow", "license": "MIT", "overwrite": True}).encode())
    print(out["id"], out["message"], out.get("notes") or "", file=sys.stderr)
    assert out["id"] == "user_" + f.stem, out["id"]
old = json.loads((d / "ids.json").read_text()) if (d / "ids.json").exists() else {}
ids = {}
for f in sorted(d.glob("pictures/aa_*.png")):
    ids[f.stem] = req("/api/images/%s" % f.name, f.read_bytes(), "image/png", "PUT")["id"]
for ident in set(old.values()) - set(ids.values()):     # only our own earlier versions: the desk holds 96 pictures
    req("/api/images/delete", json.dumps({"id": ident}).encode(), soft=True)
(d / "ids.json").write_text(json.dumps(ids, indent=1))
print(len(ids), "pictures", file=sys.stderr)
