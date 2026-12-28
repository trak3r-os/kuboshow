"""Renders the Super Demo on this PC without a screen, through KuboShow's own renderer, at 800x600.

    python preview.py prepare WORK            shaders, pictures, clips and a local show.json into WORK
    python preview.py render WORK 1,2,3       three moments of each of those scenes into WORK/frames
    python preview.py sheets WORK             contact sheets WORK/sheet_1.png ... (four scenes each)
    python preview.py strip WORK 5 [N]        N frames across scene 5 into WORK/strip_05.png

The live Amiga is replaced by a still (build.py --no-live). CLIPS_DIR says where the MP4 clips are.
Needs the venv of the desk (PyOpenGL, Pillow, av, shaderbang). KuboShow's source is only read.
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
CLIPS = Path(os.environ.get("CLIPS_DIR", "~/kuboshow-clips")).expanduser()
W, H = 800, 600

mode, work = sys.argv[1], Path(sys.argv[2]).resolve()
os.environ.update(EGL_PLATFORM="surfaceless", PYOPENGL_PLATFORM="egl", KUBOSHOW_IMAGES=str(work / "images"),
                  KUBOSHOW_USER_SHADERS=str(work / "user_shaders"))
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]


def prepare():
    import shader_import
    import user_images
    for d in ("images", "user_shaders", "media", "frames"):
        (work / d).mkdir(parents=True, exist_ok=True)
    for old in (work / "images").iterdir():
        old.unlink()
    for f in sorted((HERE / "shaders").glob("*.glsl")):
        out = shader_import.convert(f.read_text(), f.stem.replace("_", " ").title(), "KuboShow", "MIT")
        (work / "user_shaders" / (out.id + ".glsl")).write_text(out.source)
    user_images.set_dir(work / "images")
    ids = {}
    for f in sorted((HERE / "pictures").glob("*.png")):
        data = f.read_bytes()
        ids[f.stem] = user_images.upload(f.name, io.BytesIO(data), len(data))["id"]
    (work / "ids.json").write_text(json.dumps(ids, indent=1))
    for clip in CLIPS.glob("*.mp4"):
        target = work / "media" / clip.name
        if not target.exists():
            try:
                os.link(clip, target)
            except OSError:
                target.write_bytes(clip.read_bytes())
    build()


def build():
    subprocess.run([sys.executable, str(HERE / "build.py"), "--no-live", "--ids", str(work / "ids.json"),
                    "--out", str(work / "show.json"), *sys.argv[3:]], check=True)


def load():
    from model import _default_output
    from show import Store
    from video_library import ClipLibrary
    doc = json.loads((work / "show.json").read_text())
    output = _default_output()
    doc["outputs"] = [output]
    now = [0.0]
    store = Store(clock=lambda: now[0], media=ClipLibrary(work))
    store._load_show(doc)
    return doc, store, now


def frames(numbers, wanted):
    """wanted(length) -> moments inside a scene; yields (number, name, moment, picture, ms per frame)."""
    from PIL import Image
    from mesa import pbuffer
    from renderer import Renderer
    from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels, glFinish
    import ctypes
    doc, store, now = load()
    events = doc["performance"]["events"]
    starts = [e["beat"] * 60 / doc["tempo"]["bpm"] for e in events] + [doc["duration"]]
    store.transport({"action": "play"})
    with pbuffer(W, H):
        renderer = Renderer("preview", store, ROOT / "neon.glsl", offline=True)
        renderer.init(W, H)
        gl = renderer._gl
        buf = ctypes.create_string_buffer(W * H * 4)
        count = 0
        for number in numbers:
            start, end = starts[number - 1], starts[number]
            moments = wanted(end - start)
            now[0] = start + .001
            store.transport({"action": "seek", "position": now[0]})
            t, spent, n = .001, 0.0, 0
            for moment in moments:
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
                name = state["scene"]["current"]
                if error:
                    print("ERROR", name, error, flush=True)
                assert name == events[number - 1]["scene"], (name, number)
                glReadPixels(0, 0, W, H, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, buf)
                picture = Image.frombytes("RGBA", (W, H), buf.raw).transpose(Image.FLIP_TOP_BOTTOM).convert("RGB")
                yield number, name, moment, picture, spent / n * 1000


def moments_of(length):
    return [2.4, length * .55, length - .45]          # the first one after the transition


def render(numbers):
    for number, name, moment, picture, ms in frames(numbers, moments_of):
        picture.save(work / "frames" / ("%02d_%06.2f.png" % (number, moment)))
        print("%-20s %6.2f s  %5.1f ms" % (name, moment, ms), flush=True)


def sheets():
    from PIL import Image, ImageDraw
    names = [s["name"] for s in json.loads((work / "show.json").read_text())["scenes"]]
    for page in range((len(names) + 3) // 4):
        sheet = Image.new("RGB", (1212, 4 * 318), (90, 90, 90))
        for row, number in enumerate(range(page * 4 + 1, min(page * 4 + 5, len(names) + 1))):
            for col, f in enumerate(sorted((work / "frames").glob("%02d_*.png" % number))[:3]):
                sheet.paste(Image.open(f).resize((400, 300), Image.LANCZOS), (col * 406, row * 318 + 16))
            ImageDraw.Draw(sheet).text((4, row * 318 + 3), names[number - 1], fill=(255, 255, 255))
        sheet.save(work / ("sheet_%d.png" % (page + 1)))
        print(work / ("sheet_%d.png" % (page + 1)))


def strip(number, count):
    from PIL import Image
    shots = [p for _, _, _, p, _ in frames([number], lambda length: [(i + .5) * length / count for i in range(count)])]
    sheet = Image.new("RGB", (4 * 406, (count + 3) // 4 * 306), (90, 90, 90))
    for i, p in enumerate(shots):
        sheet.paste(p.resize((400, 300), Image.LANCZOS), (i % 4 * 406, i // 4 * 306))
    sheet.save(work / ("strip_%02d.png" % number))
    print(work / ("strip_%02d.png" % number))


if mode == "prepare":
    prepare()
elif mode == "build":
    build()
elif mode == "render":
    numbers = sorted(int(n) for n in sys.argv[3].split(","))        # the desk's clock only goes forward
    for n in numbers:
        for old in (work / "frames").glob("%02d_*.png" % n):
            old.unlink()
    render(numbers)
elif mode == "sheets":
    sheets()
elif mode == "strip":
    strip(int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 8)
