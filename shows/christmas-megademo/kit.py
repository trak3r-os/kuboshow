"""Shorthand for building KuboShow scenes and shows."""
import json
from pathlib import Path
IMG = {k: "textura:" + v for k, v in json.loads(Path(__file__).with_name("letters").joinpath("ids.json").read_text()).items()}  # written by assets.sh
N = {"text": "", "deckB": "texture", "mix": 0, "level": 1.0, "speed": 1.0, "fit": "cover"}
BEND = ("kaleidoscope", "mirror", "swirl", "ripple", "pixelate", "feedback", "feedback_warp", "slit_scan", "pixel_sort", "neon_edges", "solarize", "posterize", "thermal", "duotone")
def layer(id, source, opacity=1.0, blend="normal", shader=None, **params):
    d = {"id": id, "name": id.replace("_", " ").capitalize(), "source": source, "enabled": True, "opacity": opacity, "blend": blend, "mask": None, "params": params}
    if shader: d["shader"] = shader
    return d
def letters(atlas, logo=0, wave=0, bars=0, snow=0, hue=0.0, id="letters", **k):
    return layer(id, "neon", shader="user_demo_letters", ch0=IMG[atlas], mando1=logo, mando2=wave, mando3=bars, mando4=snow, hue=hue, **k)
def clip(id, name, opacity=1.0, blend="screen", **p): return layer(id, "live", opacity, blend, clip=name + ".mp4", **p)
def title(id, text, x=0, y=0, scale=1.0, font="orbitron", material="esmalte", **p):  # 3D letters facing the room; text None = the scene's own text
    q = dict(posX=x, posY=y, scale=scale, font=font, material=material, spin=0.0, rotX=0.0, rotY=0.0, depth=.12, level=1.0); q.update(p)
    return layer(id, "text", **(q if text is None else {"text": text, **q}))
def model(id, name, material="cromo", x=0, y=0, scale=1.0, spin=.6, **p): return layer(id, "object", model=name, material=material, posX=x, posY=y, scale=scale, spin=spin, **p)
def sprite(id, name, x=0, y=0, scale=.8, opacity=1.0, blend="normal", **p): return layer(id, "sprite", opacity, blend, sprite=name, sprite_x=x, sprite_y=y, sprite_scale=scale, **p)
def scene(name, shader=None, clip=None, live=False, layers=(), fade=.8, transition=None, bind=(), fixed=None, **base):
    b = dict(N); s = {"name": name, "shader": shader or "neon", "base": b, "fade": fade}
    if clip: b.update(deckA="live", clip=clip + ".mp4")
    elif live: b.update(deckA="neon", ch0="video:captura0"); s["shader"] = "user_amiga_screen"
    else: b["deckA"] = "neon"
    b.update(base)
    if layers or fixed:  # with layers the decks are not drawn: the picture becomes the first layer, with the effects that bend it
        q = {k: b.pop(k) for k in BEND if k in b}
        q.update({k: b[k] for k in ("ch0", "clip") if k in b})  # the rest is inherited from the scene, so sound can move it
        q.update(fixed or {})
        s["layers"] = [layer("background", "live", **q) if clip else layer("background", "neon", shader=s["shader"], **q), *layers]
    if transition: s["transition"] = transition
    if bind: s["bindings"] = [{"source": a, "param": p, "low": lo, "high": hi} for a, p, lo, hi in bind]
    return s
def show(name, scenes, bpm=120, event=None, **k):
    d = {"name": name, "duration": 60.0, "loop": True, "scenes": scenes, "cues": [s["name"] for s in scenes],
         "tempo": {"enabled": True, "mode": "manual", "bpm": bpm, "lfos": [{"id": 1, "wave": "sine", "beats": 16}, {"id": 2, "wave": "sine", "beats": 4}]}, **k}
    if event: d["event"] = event
    Path(__file__).with_name("shows").joinpath(name + ".json").write_text(json.dumps(d, ensure_ascii=False, indent=1)); print(name, len(scenes), "scenes")
