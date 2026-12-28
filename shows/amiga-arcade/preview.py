"""Renders Amiga Arcade on this PC without a screen, through KuboShow's own renderer, at 800x600.

    python preview.py prepare WORK                     shaders, pictures, clips and fake captures into WORK
    python preview.py render WORK NAME[,NAME] [T,T..] [live|recorded]   frames of those scenes at those seconds
    python preview.py sheet WORK OUT.png NAME[,NAME] [T,T..]            one row per scene

The live Amiga is replaced by a capture-shaped clip (640 x 480, the loop of the program placed where the capture
card puts the Amiga picture), so the live path is what is drawn. Needs the venv of the desk (PyOpenGL, Pillow, av,
shaderbang). KuboShow's source is only read: the clips are added to the asset list of this process.
"""
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[2] / "live/shaderdesk"
W, H = 800, 600
STEP = 600.0                       # seconds between scenes on the preview's timeline

mode, work = sys.argv[1], Path(sys.argv[2]).resolve()
os.environ.update(EGL_PLATFORM="surfaceless", PYOPENGL_PLATFORM="egl", KUBOSHOW_IMAGES=str(work / "images"),
                  KUBOSHOW_USER_SHADERS=str(work / "user_shaders"))
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(HERE)]


def add_clips():
    import catalog
    plain = catalog.listar_assets

    def listar(assets_dir=None):
        out = plain(assets_dir)
        out["videos"].update({f.stem: str(f) for f in sorted((work / "videos").glob("*.mp4"))})
        return out

    catalog.listar_assets = listar


def fake_capture(source, target):
    """640 x 480: the clip where the capture card puts the Amiga (u .213-.853, v .043-.931 from the bottom)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf",
                    "scale=410:426:flags=lanczos,pad=640:480:136:33:black,setsar=1", "-an", "-c:v", "libx264",
                    "-crf", "18", "-pix_fmt", "yuv420p", str(target)], check=True)


def prepare():
    add_clips()
    import shader_import
    import user_images
    for d in ("images", "user_shaders", "media", "videos", "frames"):
        (work / d).mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(HERE / "build.py"), "--ids", str(work / "none.json"), "--out", str(work)], check=True,
                   stdout=subprocess.DEVNULL)
    for f in sorted((HERE / "shaders").glob("*.glsl")):
        out = shader_import.convert(f.read_text(), f.stem.replace("_", " ").title(), "KuboShow", "MIT")
        (work / "user_shaders" / (out.id + ".glsl")).write_text(out.source)
    if not (work / "ids.json").exists() or "nopictures" not in sys.argv:
        for old in (work / "images").iterdir():
            old.unlink()
        user_images.set_dir(work / "images")
        ids = {}
        for f in sorted((HERE / "pictures").glob("*.png")):
            data = f.read_bytes()
            ids[f.stem] = user_images.upload(f.name, io.BytesIO(data), len(data))["id"]
        (work / "ids.json").write_text(json.dumps(ids, indent=1))
    for clip in sorted((HERE / "clips").glob("aa_*.mp4")):
        target = work / "videos" / clip.name
        if not target.exists() or target.stat().st_mtime < clip.stat().st_mtime:
            target.write_bytes(clip.read_bytes())
            if not clip.stem.startswith("aa_wall"):
                fake_capture(clip, work / "videos" / ("cap_%s.mp4" % clip.stem[3:]))
    build()


def build():
    subprocess.run([sys.executable, str(HERE / "build.py"), "--ids", str(work / "ids.json"), "--out", str(work)], check=True)


def load(which):
    add_clips()
    from model import _default_output
    from show import Store
    from video_library import ClipLibrary
    from programs import PROGRAMS
    doc = json.loads((work / ("show.json" if which == "live" else "recorded.json")).read_text())
    keys = {p["name"]: p["key"] for p in PROGRAMS}
    for s in doc["scenes"]:
        for layer in s["layers"]:
            if layer["params"].get("ch0") == "video:captura0":
                layer["params"]["ch0"] = "video:cap_" + keys[s["name"]]
    doc["performance"]["events"] = [{"id": "p%02d" % i, "name": s["name"], "beat": i * STEP * 125 / 60 or .05,
                                     "scene": s["name"], "effects": {}} for i, s in enumerate(doc["scenes"])]
    doc["duration"], doc["loop"] = STEP * len(doc["scenes"]), False
    output = _default_output()
    doc["outputs"] = [output]
    now = [0.0]
    store = Store(clock=lambda: now[0], media=ClipLibrary(work))
    store._load_show(doc)
    return doc, store, now


def frames(names, wanted, which="live"):
    """yields (name, moment, picture, ms per frame); scenes in the order of the show (the clock only goes forward)."""
    from PIL import Image
    from mesa import pbuffer
    from renderer import Renderer
    from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels, glFinish
    import ctypes
    doc, store, now = load(which)
    order = [s["name"] for s in doc["scenes"]]
    assert not set(names) - set(order), set(names) - set(order)
    store.transport({"action": "play"})
    with pbuffer(W, H):
        renderer = Renderer("preview", store, ROOT / "neon.glsl", offline=True)
        renderer.init(W, H)
        gl = renderer._gl
        buf = ctypes.create_string_buffer(W * H * 4)
        count = 0
        for name in sorted(names, key=order.index):
            start = order.index(name) * STEP
            now[0] = start + .001
            store.transport({"action": "seek", "position": now[0]})
            t, spent, n = .001, 0.0, 0
            for moment in wanted:
                while True:
                    t = min(t + 1 / 30, moment)          # one frame: the shaders count them
                    now[0] = start + t
                    count += 1
                    a = time.perf_counter()
                    renderer.render(count, now[0])
                    glFinish()
                    spent += time.perf_counter() - a
                    n += 1
                    if t >= moment:
                        break
                state = store.state()
                error = state["render"].get("error")
                if error:
                    print("ERROR", name, error, flush=True)
                assert state["scene"]["current"] == name, (name, state["scene"]["current"])
                glReadPixels(0, 0, W, H, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, buf)
                picture = Image.frombytes("RGBA", (W, H), buf.raw).transpose(Image.FLIP_TOP_BOTTOM).convert("RGB")
                yield name, moment, picture, spent / n * 1000


def moments(arg):
    return [float(x) for x in arg.split(",")] if arg else [1, 5, 10, 20]


def sheet(out, names, times, which="live", cell=400):
    from PIL import Image, ImageDraw
    rows = {}
    for name, moment, picture, ms in frames(names, times, which):
        picture.save(work / "frames" / ("%s_%05.1f.png" % (name.replace(" ", "_"), moment)))
        rows.setdefault(name, []).append((moment, picture))
        print("%-20s %5.1f s  %5.1f ms" % (name, moment, ms), flush=True)
    ch = cell * 3 // 4
    img = Image.new("RGB", (len(times) * (cell + 6), len(rows) * (ch + 18)), (90, 90, 90))
    for r, (name, shots) in enumerate(rows.items()):
        for c, (moment, p) in enumerate(shots):
            img.paste(p.resize((cell, ch), Image.LANCZOS), (c * (cell + 6), r * (ch + 18) + 16))
            ImageDraw.Draw(img).text((c * (cell + 6) + 4, r * (ch + 18) + 3), "%s  %g s" % (name, moment), fill=(255, 255, 255))
    img.save(out)
    print(out)


if mode == "prepare":
    prepare()
elif mode == "build":
    build()
elif mode in ("render", "sheet"):
    if mode == "sheet":
        out, rest = sys.argv[3], sys.argv[4:]
    else:
        out, rest = str(work / "last.png"), sys.argv[3:]
    sheet(out, rest[0].split(","), moments(rest[1] if len(rest) > 1 else ""), rest[2] if len(rest) > 2 else "live")
