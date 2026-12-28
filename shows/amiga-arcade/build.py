"""Builds the two shows of Amiga Arcade and glues the shaders together.

    python3 build.py                  show.json ("Amiga Arcade", the Amiga launches the scenes) and
                                      recorded.json ("Amiga Arcade Recorded", clips on a timeline)
    python3 build.py --scale .85      render scale of both shows (default .67)

shaders/*.glsl are written from src/*.glsl (the desk imports one file per shader: //#include is expanded here).
Picture ids come from ids.json (assets.py writes it on the desk's machine).

Every scene is one layer running one of the shaders that time themselves from iFrame (0 when the scene starts, 30 a
second). Each scene has a layer id of its own, so that the count starts again whatever the order of the list is.
The clips are sampled by the shaders as channels, so the aa_*.mp4 files have to be in the desk's assets folder
(push.py puts them there).
"""
import argparse
import json
from pathlib import Path

from programs import ORDER, PROGRAMS, SECONDS

HERE = Path(__file__).resolve().parent
BPM = 125

ap = argparse.ArgumentParser()
ap.add_argument("--scale", type=float, default=.67)
ap.add_argument("--ids", default=str(HERE / "ids.json"))
ap.add_argument("--out", default=str(HERE))
args = ap.parse_args()

# ---------------------------------------------------------------- shaders
common = (HERE / "src" / "common.glsl").read_text()
(HERE / "shaders").mkdir(exist_ok=True)
# one shader for each frame: the Pi compiles a shader when it is first drawn, and the picture stands still meanwhile
VARIANTS = {"aa_bookend": ("aa_bookend", ""), "aa_wall": ("aa_wall", ""),
            "aa_cabinet": ("aa_screen", "#define MODE 0\n"), "aa_crt": ("aa_screen", "#define MODE 1\n"),
            "aa_cinema": ("aa_screen", "#define MODE 2\n"), "aa_horizon": ("aa_screen", "#define MODE 3\n"),
            "aa_monitor": ("aa_screen", "#define MODE 4\n"), "aa_cube": ("aa_stage", "#define MODE 0\n"),
            "aa_corridor": ("aa_stage", "#define MODE 1\n"), "aa_wait": ("aa_stage", "#define MODE 1\n#define WAITING\n")}
for old in (HERE / "shaders").glob("aa_*.glsl"):
    old.unlink()
for name, (source, defines) in VARIANTS.items():
    text = (HERE / "src" / (source + ".glsl")).read_text()
    (HERE / "shaders" / (name + ".glsl")).write_text(text.replace("//#include common.glsl\n", defines + common))

# ---------------------------------------------------------------- shows
ids = json.loads(Path(args.ids).read_text()) if Path(args.ids).exists() else {}
BY_KEY = {p["key"]: p for p in PROGRAMS}
# every value a scene or a binding touches: a launch keeps what the previous scene left, so all are reset
EFFECTS = ("bloom", "aberration", "kaleidoscope", "pixelate", "feedback", "feedback_warp", "vignette", "mirror", "swirl",
           "ripple", "ink_edges", "neon_edges", "duotone", "thermal", "glitch", "crt", "solarize", "posterize", "led_wall")
RESET = dict({k: 0 for k in EFFECTS}, text="", deckA="neon", deckB="texture", mix=0, level=1.0, speed=1.0, fit="cover",
             hue=0.5, mando1=0.0, mando2=0.5, mando3=0.5, mando4=0.0, ch0="auto", clip="", strobe=0, flash=0)


def picture(name):
    return "textura:" + ids.get(name, "upload_%s_00000000" % name)          # a placeholder until assets.py has run


def scene(number, name, shader, hue, note="", **params):
    ident = "aa%02d" % number
    layer = {"id": ident, "name": name, "source": "neon", "shader": "user_" + shader, "enabled": True, "opacity": 1.0,
             "blend": "normal", "mask": None, "params": dict(params, hue=hue)}
    return {"name": name, "shader": "neon", "base": dict(RESET, hue=hue), "fade": .8, "layers": [layer],
            "bindings": [{"source": "lfo.1", "param": "mando1", "low": 1, "high": 0}]}


def build_scene(number, item, recorded):
    """(scene, seconds it stays on the timeline of the recorded show)."""
    if item == "@coin":
        return scene(number, "Insert Coin", "aa_bookend", .0, mando2=0.0, ch0=picture("aa_coin")), 12.0
    if item == "@over":
        return scene(number, "Game Over", "aa_bookend", .05, mando2=1.0, ch0=picture("aa_coin"), ch1=picture("aa_greets1"),
                     ch2=picture("aa_greets2"), ch3=picture("aa_greets3")), 24.0
    if item == "@wall":
        return scene(number, "Monitor Wall", "aa_wall", .55, ch0="video:aa_wall_a", ch1="video:aa_wall_b",
                     ch2=picture("aa_coin")), 24.0
    p = BY_KEY[item]
    opening = p["opening"]
    shader = "aa_wait" if opening > 20 else "aa_" + p["frame"]
    if recorded:                                   # nothing loads: short openings, but Concrete's wait is a show
        opening = 22.0 if opening > 20 else min(opening, 5.0)
    params = dict(mando3=opening / 40.0, mando4=1.0 if recorded else 0.0,
                  ch0="video:aa_" + p["key"] if recorded else "video:captura0", ch1=picture("aa_t_" + p["key"]))
    if shader == "aa_wait":
        params["ch2"] = picture("aa_precalc")
    return scene(number, p["name"], shader, p["hue"], **params), opening + 1.3 + 22.0


def show(name, recorded):
    scenes, events, at = [], [], 0.0
    for number, item in enumerate(ORDER, 1):
        s, seconds = build_scene(number, item, recorded)
        scenes.append(s)
        if recorded:
            # the first event sits a hair after 0: a stopped desk then does not start before Play is pressed
            events.append({"id": "a%02d" % number, "name": s["name"], "beat": round(at * BPM / 60, 3) or .05,
                           "scene": s["name"], "effects": {}})
            at += seconds
        else:
            at += SECONDS[item]
    return {"name": name, "duration": round(at, 3), "loop": recorded, "scenes": scenes,
            "cues": [s["name"] for s in scenes], "quality": {"mode": "manual", "scale": args.scale},
            "tempo": {"enabled": True, "mode": "manual", "bpm": BPM, "lfos": [{"id": 1, "wave": "ramp", "beats": 1}]},
            "performance": {"meter": {"beats": 4, "unit": 4}, "events": events}}


if __name__ == "__main__":
    out = Path(args.out)
    for filename, name, recorded in (("show.json", "Amiga Arcade", False),
                                     ("recorded.json", "Amiga Arcade Recorded", True)):
        doc = show(name, recorded)
        (out / filename).write_text(json.dumps(doc, ensure_ascii=False, indent=1))
        print("%-22s %2d scenes, %d:%02d  %s" % (name, len(doc["scenes"]), doc["duration"] // 60, doc["duration"] % 60, filename))
    need = ["aa_t_" + p["key"] for p in PROGRAMS] + ["aa_coin", "aa_greets1", "aa_greets2", "aa_greets3", "aa_precalc"]
    missing = [n for n in need if n not in ids]
    if missing:
        print("NO picture ids yet (run assets.py):", missing)
