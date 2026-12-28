"""Runs where the desk runs (the Pi): makes the show "Amiga Live" = the show "Amiga Arcade" plus the scenes
"Amiga Wall" and "Amiga Drag", which the Jukebox on the Amiga asks for by name.

    python3 scenes.py [--load]            KUBOSHOW_URL (http://127.0.0.1:8090), KUBOSHOW_DATA (~/kuboshow-data)
    python3 scenes.py --print FILE        only build it from a saved "Amiga Arcade" show file and print it

It imports one small shader of its own (shaders/al_screen.glsl) and writes one show file; "Amiga Arcade" is not
touched. Run amiga-arcade/deploy.sh first if the desk does not have that show yet.
"""
import copy
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = os.environ.get("KUBOSHOW_URL", "http://127.0.0.1:8090")
DATA = Path(os.environ.get("KUBOSHOW_DATA", "~/kuboshow-data")).expanduser() / "shows"
SCENES = (("al01", "Amiga Wall", .08), ("al02", "Amiga Drag", .6))


def call(path, body):
    r = urllib.request.Request(B + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(r, timeout=60).read())
    except urllib.error.HTTPError as e:
        sys.exit("%s %s: %s" % (path, e.code, e.read().decode()[:400]))


def build(arcade):
    show = copy.deepcopy(arcade)
    show["name"] = "Amiga Live"
    names = {name for _, name, _ in SCENES}
    show["scenes"] = [s for s in show["scenes"] if s["name"] not in names]
    model = show["scenes"][0]                       # its base values reset whatever the scene before had set
    for ident, name, hue in SCENES:
        layer = {"id": ident, "name": name, "source": "neon", "shader": "user_al_screen", "enabled": True,
                 "opacity": 1.0, "blend": "normal", "mask": None, "params": {"hue": hue, "ch0": "video:captura0"}}
        show["scenes"].append({"name": name, "shader": "neon", "base": dict(model["base"], hue=hue), "fade": .8,
                               "layers": [layer], "bindings": copy.deepcopy(model.get("bindings", []))})
    show["cues"] = [c for c in show.get("cues", []) if c not in names] + [name for _, name, _ in SCENES]
    return show


if __name__ == "__main__":
    if "--print" in sys.argv:
        print(json.dumps(build(json.loads(Path(sys.argv[sys.argv.index("--print") + 1]).read_text())), indent=1))
        sys.exit()
    source = DATA / "Amiga Arcade.json"
    if not source.is_file():
        sys.exit("there is no %s: run amiga-arcade/deploy.sh first" % source)
    out = call("/api/shader/import", {"code": (HERE / "shaders" / "al_screen.glsl").read_text(), "title": "Al Screen",
                                      "author": "KuboShow", "license": "MIT", "overwrite": True})
    assert out["id"] == "user_al_screen", out["id"]
    target = DATA / "Amiga Live.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(build(json.loads(source.read_text())), ensure_ascii=False, indent=1))
    os.replace(tmp, target)
    print("saved", target)
    if "--load" in sys.argv:
        call("/api/project", {"action": "load", "name": "Amiga Live"})
        print("loaded Amiga Live")
