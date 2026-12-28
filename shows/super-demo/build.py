"""Builds show.json, the "Super Demo" show: 16 scenes, 96 bars at 125 bpm (3 min 4 s), looping.

    python3 build.py                     rebuild show.json (picture ids from ids.json)
    python3 build.py --lite 04,12        the same with the lighter version of those scenes (--lite all for every one)
    python3 build.py --no-live           a still Amiga picture instead of the capture card
    python3 build.py --scale .5          render scale of the whole show (default .67)

Movement: the scenes start on the arrangement. What has to happen at a given moment of a scene (countdown, words,
scroller) is timed by the shaders themselves from iFrame, which starts at 0 with the scene; the LFOs only pulse and
sway. So the desk's plain Play button works and the phase of the beat clock does not matter.
No zones and no acts (they switch the desk to a much slower program): the words are pictures drawn by the shaders.
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BPM = 125
BAR = 4 * 60 / BPM            # 1.92 s
TOTAL_BARS = 96

PI_LITE = "02,06,08,10,12,16"    # measured on the Pi 4: for 27 fps or more and no scene start frozen over half a second
ap = argparse.ArgumentParser()
ap.add_argument("--lite", default=PI_LITE)        # --lite none for the full version of every scene
ap.add_argument("--no-live", action="store_true")
ap.add_argument("--scale", type=float, default=.67)
ap.add_argument("--ids", default=str(HERE / "ids.json"))
ap.add_argument("--out", default=str(HERE / "show.json"))
args = ap.parse_args()

PICTURES = ("sd_logo", "sd_super", "sd_demo", "sd_breathe", "sd_live", "sd_mega", "sd_overdrive", "sd_big", "sd_count", "sd_strip", "sd_still")
ids = json.loads(Path(args.ids).read_text()) if Path(args.ids).exists() else {}


def picture(name):
    return ids.get(name, "upload_%s_00000000" % name)          # a placeholder until assets.py has run


def tex(name):
    return "textura:" + picture(name)


LIVE = tex("sd_still") if args.no_live else "video:captura0"

# every value a scene, a layer or a binding touches: a launch keeps what the previous scene left, so all are reset.
EFFECTS = ("bloom", "aberration", "kaleidoscope", "pixelate", "feedback", "feedback_warp", "vignette", "mirror", "swirl",
           "ripple", "ink_edges", "neon_edges", "duotone", "thermal", "glitch", "crt", "solarize", "posterize", "led_wall")
RESET = dict({k: 0 for k in EFFECTS}, text="", deckA="neon", deckB="texture", mix=0, level=1.0, speed=1.0, fit="cover",
             hue=0.5, mando1=0.0, mando2=0.5, mando3=0.5, mando4=0.0, ch0="auto", clip="", strobe=0, flash=0)


def layer(id, source, opacity=1.0, blend="normal", shader=None, mask=None, **params):
    d = {"id": id, "name": id.replace("_", " ").capitalize(), "source": source, "enabled": True, "opacity": opacity,
         "blend": blend, "mask": mask, "params": params}
    if shader:
        d["shader"] = shader
    return d


def shader(id, name, opacity=1.0, blend="normal", ch0=None, mask=None, **p):
    if ch0:
        p["ch0"] = ch0
    return layer(id, "neon", opacity, blend, "user_" + name, mask, **p)


def clip(id, name, opacity=1.0, blend="screen", mask=None, **p):
    return layer(id, "live", opacity, blend, mask=mask, clip=name + ".mp4", **p)


def model(id, name, material="cromo", x=0.0, y=0.0, scale=1.0, spin=.6, **p):
    q = dict(model=name, material=material, posX=x, posY=y, scale=scale, spin=spin, rotX=0.0, rotY=0.0, level=1.0)
    q.update(p)
    return layer(id, "object", **q)


def title(id, text, x=0.0, y=0.0, scale=.8, font="bungee", material="cromo", **p):
    q = dict(text=text, posX=x, posY=y, scale=scale, font=font, material=material, spin=0.0, rotX=0.0, rotY=0.0, depth=.22, level=1.0)
    q.update(p)
    return layer(id, "text", **q)


def sprite(id, name, x=0.0, y=0.0, scale=.8, opacity=1.0, blend="normal", **p):
    return layer(id, "sprite", opacity, blend, sprite=name, sprite_x=x, sprite_y=y, sprite_scale=scale, **p)


def scroller(row, height, opacity=1.0, id="scroller", **p):
    return shader(id, "sd_scroller", opacity, ch0=tex("sd_strip"), mando2=row / 8, mando3=height, **p)




KICK = ("lfo.1", "mando1", 1, 0)          # 1 on the beat, down to 0 before the next one


def kick(param, rest, hit):
    return ("lfo.1", param, hit, rest)


SCENES = []
bar = 0


def scene(name, bars, layers, bind=(), transition="crossfade", fade=.7, lite=None, note="", **base):
    """A scene of `bars` bars. lite = {"drop": [layer ids], "layers": {id: params}, "base": values}."""
    global bar
    assert bar % bars == 0, (name, bar, bars)
    number = name.split()[0]
    if lite and (args.lite == "all" or number in args.lite.split(",")):
        layers = [layer_ for layer_ in layers if layer_["id"] not in lite.get("drop", ())]
        for layer_ in layers:
            layer_["params"].update(lite.get("layers", {}).get(layer_["id"], {}))
        base.update(lite.get("base", {}))
        kept = {layer_["id"] for layer_ in layers}
        bind = [b for b in bind if not b[1].startswith("layers.") or b[1].split(".")[1] in kept]
    assert len(layers) <= 6, name
    bindings = [KICK, *bind]
    s = {"name": name, "shader": "neon", "base": dict(RESET, **base), "fade": fade, "layers": layers,
         "bindings": [{"source": a, "param": p, "low": lo, "high": hi} for a, p, lo, hi in bindings]}
    if transition != "crossfade":
        s["transition"] = transition
    SCENES.append((bar, bars, s, note))
    bar += bars


# ---------------------------------------------------------------- act 1: out of the dark (bars 0-24)
scene("01 Ignition", 8, [
    shader("ignition", "sd_ignition", ch0=tex("sd_logo")),
], transition="dip", fade=1.6, note="black, a spark, a copper horizon, dust, then the logo lands")
scene("02 Copper Rising", 4, [
    clip("copper", "amiga_copper", 1.0, "normal"),
    clip("kefrens", "amiga_kefrens", 1.0, "screen", mirror=1.0),
    title("word", "68020", 0, 0, .66, "bungee", "esmalte", depth=.45, rotX=-14.0, level=1.0),
], bind=[("lfo.2", "layers.word.posY", -.34, .44), ("lfo.3", "layers.word.rotY", -24, 24),
         ("lfo.1", "layers.copper.ripple", .35, 0)],
    transition="wipe-up", hue=.08, lite={"drop": ["kefrens"]},
    note="copper bars rippling on the beat, mirrored Kefrens bars, a big cream 68020 rises")

scene("03 Warp", 4, [
    shader("warp", "sd_hyper", mando3=1.0),
    model("head", "horse_head", "cromo", 0, .06, .8, 0.0),
    title("word", "68K CODE", 0, -.74, .48, "orbitron", "esmalte", hue=.52),
], bind=[("lfo.3", "layers.head.scale", .55, 1.2), ("lfo.2", "layers.head.rotY", -45, 45),
         ("lfo.3", "layers.head.rotX", -12, 12)],
    transition="iris", hue=.55, lite={"drop": ["word"]},
    note="hyperspace; a chrome horse head flies out of the nebula, 68K CODE")

scene("04 Tunnel", 8, [
    shader("tunnel", "sd_tunnel", mando2=.5, mando3=.8),
    clip("bobs", "amiga_shadebobs", .85, "screen"),
    model("knot", "torus_knot_2_5", "cromo", 0, .1, .8, 1.3),
    scroller(0, .04),
], bind=[("lfo.3", "layers.tunnel.mando2", .1, .9), kick("layers.knot.scale", .72, .86), ("lfo.3", "layers.knot.rotX", -50, 50),
         ("lfo.2", "layers.bobs.swirl", 0, .55)],
    transition="dissolve", hue=.55, lite={"drop": ["bobs"]},
    note="hexagon corridor of light panels, shade bobs, a chrome knot that pumps, the first scroller")

# ---------------------------------------------------------------- act 2: first peak (bars 24-40)
scene("05 Super Demo", 4, [
    clip("roto", "amiga_rotozoom", 1.0, "normal"),
    shader("words", "sd_word", ch0=tex("sd_super"), ch1=tex("sd_demo")),
], bind=[("lfo.3", "layers.roto.kaleidoscope", .55, 1.0), ("lfo.1", "layers.roto.aberration", .6, 0)],
    transition="glitch", vignette=.45,
    note="Amiga rotozoom folded into a kaleidoscope, SUPER then DEMO slam in full screen")
scene("06 Amiga 4000", 4, [
    clip("back", "amiga_tunel", .42, "normal"),
    shader("letters", "sd_bigword", 0.0, ch0=tex("sd_big"), mando2=0.0, mando3=0.0),
    clip("fill", "amiga_plasma", 1.0, "normal", mask={"layer": "letters", "channel": "alpha", "invert": False}),
    shader("rim", "sd_bigword", ch0=tex("sd_big"), mando2=1.0, mando3=0.0),
], bind=[("lfo.3", "layers.back.kaleidoscope", .2, .9)],
    transition="wipe-right", hue=.85, lite={"drop": ["back"], "layers": {"rim": {"mando2": .75}}},
    note="giant waving letters AMIGA 4000 filled with the Amiga plasma, pumping on the beat")

scene("07 Sunset", 8, [
    shader("land", "sd_horizon", mando2=1.0),
    title("word", "BOING!", 0, .72, .56, "bungee", "esmalte", depth=.35, level=1.0),
], bind=[("lfo.2", "layers.word.rotY", -28, 28), kick("layers.word.scale", .6, .68), ("lfo.3", "layers.word.hue", .08, .16)],
    transition="crossfade", fade=1.0, lite={"drop": ["word"]},
    note="synth sunset, striped sun, neon mountains, grid; a checkered ball bounces once per beat; 3D BOING!")

# ---------------------------------------------------------------- act 3: the calm (bars 40-60)
scene("08 Abyss", 8, [
    shader("sea", "sd_jelly"),
    clip("water", "amiga_agua", .5, "multiply"),
    model("fish_a", "blub", "holograma", 0, -.5, .38, 0.0, rotY=90.0, hue=.07),
], bind=[("lfo.3", "layers.fish_a.posX", -.55, .55), ("lfo.3", "layers.fish_a.rotY", 55, 125), ("lfo.2", "layers.fish_a.posY", -.62, -.4), ("lfo.1", "layers.fish_a.rotZ", -5, 5)],
    transition="dissolve", fade=2.0, hue=.5, lite={"drop": ["water"]},
    note="glass jellyfish with tentacles in the deep, Amiga water as caustics, a fish hovers")

scene("09 Aurora", 8, [
    shader("sky", "sd_aurora", mando3=.85, ch0=tex("sd_breathe")),
    clip("swarm", "amiga_puntos", .9, "screen", duotone=.6),
], bind=[("lfo.3", "layers.sky.mando3", .65, 1.0)], transition="crossfade", fade=2.0,
    lite={"drop": ["swarm"]}, note="aurora and moon over still water, a slow cloud of Amiga dots, the word BREATHE")
scene("10 Crystal", 4, [
    clip("julia", "amiga_julia", 1.0, "normal", mirror=1.0),
    sprite("halo", "neon_ring", 0, 0, 1.6, .9, "add"),
    model("star", "estrella_cristal", "cromo", 0, 0, 1.0, .9),
], bind=[("lfo.3", "layers.julia.swirl", 0, .7), ("lfo.2", "layers.julia.kaleidoscope", .35, 1.0), ("lfo.2", "layers.halo.sprite_scale", 1.2, 2.0), ("lfo.3", "layers.star.scale", .65, 1.25), ("lfo.2", "layers.star.rotX", -40, 40),
         ("lfo.3", "layers.star.hue", .6, .95)],
    transition="iris", fade=1.0, hue=.75, lite={"drop": ["halo"]},
    note="mirrored Julia set swirling, a crystal star grows inside a ring of neon dots")

# ---------------------------------------------------------------- act 4: the bigger peak (bars 60-80)
scene("11 Countdown", 4, [
    shader("rings", "sd_rings"),
    clip("spiral", "amiga_espiral", .3, "screen"),
    shader("digits", "sd_bigword", ch0=tex("sd_count"), mando2=0.0, mando3=1.0),
], bind=[("lfo.3", "layers.spiral.swirl", .1, .7)],
    transition="glitch", hue=.75, lite={"drop": ["spiral"]},
    note="squares rushing out ever faster; 4, 3, 2, 1 one per bar")

scene("12 Mega Drop", 8, [
    shader("cubes", "sd_cubes", mando3=1.0, ch0=tex("sd_mega")),
    sprite("lasers", "laser_fan", 0, .12, 2.0, .9, "add"),
    clip("fire", "amiga_fuego", .34, "screen"),
    model("bull", "bull_head", "cromo", 0, .0, .9, 1.1, hue=.11),
], bind=[kick("layers.bull.scale", .82, .98), ("lfo.3", "layers.cubes.mando2", 0, 1), ("lfo.3", "layers.cubes.hue", .92, .14),
         ("lfo.2", "layers.bull.rotX", -18, 18)],
    transition="wipe-up", fade=.35, hue=.0, lite={"drop": ["lasers", "fire"]},
    note="cube floor with shock waves on every beat, golden bull pumping, lasers, Amiga fire; MEGA DEMO frames it")
scene("13 Live Cube", 4, [
    shader("cube", "sd_livecube", ch0=LIVE, ch1=tex("sd_live")),
], transition="glitch", hue=.55, note="the live Amiga picture on a turning cube with its reflection; LIVE / AMIGA 4000")
scene("14 Screen Corridor", 4, [
    shader("hall", "sd_hall", ch0=LIVE),
    model("bust", "marble_bust_01", "cromo", 0, -.04, 1.05, .7, hue=.86),
], bind=[kick("layers.bust.scale", 1.0, 1.12), ("lfo.2", "layers.bust.rotZ", -10, 10)], transition="wipe-right", hue=.6,
    lite={"drop": ["bust"]}, note="flying down a corridor made of live Amiga screens, a chrome marble bust turns in the middle")

# ---------------------------------------------------------------- finale (bars 80-96)
scene("15 Overdrive", 8, [
    clip("blobs", "amiga_metabolas", 1.0, "normal"),
    shader("twist", "sd_ribbons", ch0=tex("sd_overdrive")),
], bind=[("lfo.3", "layers.twist.mando2", 0, 1), ("lfo.3", "layers.twist.hue", .0, .35), ("lfo.1", "layers.blobs.aberration", .7, 0),
         ("lfo.2", "layers.blobs.kaleidoscope", .0, .6)],
    transition="iris", hue=.0, lite={"drop": ["blobs"]},
    note="three giant twisters over Amiga metaballs, OVERDRIVE on the last four bars")
scene("16 Greetings", 8, [
    shader("fireworks", "sd_burst"),
    sprite("drums", "drummer", -.72, -.76, .46),
    sprite("dancer", "dj_hands_up", .72, -.76, .46),
    scroller(4, .19, ch1=tex("sd_logo")),
], bind=[("lfo.3", "layers.fireworks.hue", .0, .3)], transition="dissolve", fade=1.0, hue=.0, lite={"drop": ["drums", "dancer"]},
    note="fireworks, the logo again, the greetings scroller, two robot players, then down to black")
assert bar == TOTAL_BARS, bar
scenes = [s for _, _, s, _ in SCENES]

# The desk builds a new deck (programs, 3D meshes: most of a second on the Pi) for every layer id it has not got, so
# ids are reused by kind of layer. A shader that times itself from iFrame only restarts if the shader before it in the
# same slot was another one: where that is not so, it keeps a slot of its own.
TIMED = ("aurora", "cubes", "hall", "horizon", "hyper", "ignition", "livecube", "ribbons", "rings", "scroller", "word")
KIND = {"neon": "sh", "live": "cl", "object": "ob", "text": "tx", "sprite": "sp"}
last = {}                       # slot -> shader it had last, going round the loop once to start with
for turn in (0, 1):
    for number, s in enumerate(scenes):
        names, count = {}, {}
        for d in s["layers"]:
            kind = KIND[d["source"]]
            count[kind] = count.get(kind, 0) + 1
            slot = "%s%d" % (kind, count[kind])
            if kind == "ob":            # a deck keeps 4 meshes: two slots hold all six models, none is read again
                slot = "ob1" if d["params"]["model"] in ("horse_head", "torus_knot_2_5", "blub") else "ob2"
            shader_name = d.get("shader", "")
            timed = shader_name[8:] in TIMED or shader_name == "user_sd_bigword" and d["params"].get("mando3", 0) > .5
            if timed and last.get(slot) == shader_name:
                slot = "%s_%d" % (slot, number)
            if kind == "sh":
                last[slot] = shader_name
            names[d["id"]] = slot
        if turn:
            for d in s["layers"]:
                d["id"] = names[d["id"]]
                d["name"] = d["id"]
                if d["mask"]:
                    d["mask"]["layer"] = names[d["mask"]["layer"]]
            for b in s["bindings"]:
                if b["param"].startswith("layers."):
                    _, ident, field = b["param"].split(".")
                    b["param"] = "layers.%s.%s" % (names[ident], field)
# the first event sits a hair after 0: a stopped desk then does not start the cold open before Play is pressed
events = [{"id": "s%02d" % i, "name": s["name"], "beat": start * 4 or .05, "scene": s["name"], "effects": {}}
          for i, (start, _, s, _) in enumerate(SCENES, 1)]
show = {"name": "Super Demo", "duration": round(TOTAL_BARS * BAR, 3), "loop": True, "scenes": scenes,
        "cues": [s["name"] for s in scenes], "quality": {"mode": "manual", "scale": args.scale},
        "tempo": {"enabled": True, "mode": "manual", "bpm": BPM, "lfos": [
            {"id": 1, "wave": "ramp", "beats": 1}, {"id": 2, "wave": "sine", "beats": 8}, {"id": 3, "wave": "sine", "beats": 16}]},
        "performance": {"meter": {"beats": 4, "unit": 4}, "events": events}}

if __name__ == "__main__":
    Path(args.out).write_text(json.dumps(show, ensure_ascii=False, indent=1))
    for start, bars, s, note in SCENES:
        a, b = start * BAR, (start + bars) * BAR
        print("%-20s %d:%05.2f - %d:%05.2f  %s" % (s["name"], a // 60, a % 60, b // 60, b % 60, note))
    missing = [p for p in PICTURES if p not in ids and (p != "sd_still" or args.no_live)]
    print(len(scenes), "scenes,", show["duration"], "s" + (", NO picture ids yet: %s" % missing if missing else ""))
