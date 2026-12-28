#!/usr/bin/env python3
"""Generates the JPEG of the catalog with the renderer over Mesa EGL."""
import argparse
import ctypes
import io
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image

from glreal import glReadPixels
from mesa import pbuffer
from renderer import Renderer
from show import Store
import camera
import camera_gl
import catalog
import instant

ROOT = Path(__file__).resolve().parents[1]
W, H = 320, 180


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "assets" / "thumbs")
    parser.add_argument("--looks", action="store_true", help="the pictures of the Play page (look_<id>.jpg) instead of the shaders")
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    if args.looks:
        renderizar([look["id"] for look in instant.LOOKS if not args.ids or look["id"] in args.ids], args.output, looks=True)
        return
    available = sorted(e["id"] for e in catalog.scan(ROOT / "shaders") if catalog.runnable(e))
    if set(args.ids) - set(available):
        parser.error("There are shaders requested outside the executable catalog")
    args.output.mkdir(parents=True, exist_ok=True)
    renderizar(args.ids or available, args.output)


def renderizar(ids, folder, looks=False):
    now = [100.0]
    store = Store(clock=lambda: now[0])
    store.update({"text": "", "deckA": "neon", "hue": .55, "level": .7, "mix": 0})
    rgba = ctypes.create_string_buffer(W * H * 4)
    desk = camera.install(camera.CameraDesk())          # the practice figure plays the person in front of the camera
    desk.command({"action": "select", "id": camera.PRACTICE})
    with pbuffer(W, H):
        renderer = Renderer("miniaturas", store, ROOT / "neon.glsl")
        renderer.init(W, H)
        gl = renderer._gl
        ago = [0.0]                     # the dancer has a clock of their own, to be caught always at the same step
        camera_gl.stage(gl).clock = lambda: now[0] - ago[0]
        try:
            for index, ident in enumerate(ids):
                renderer._decks.liberar()
                renderer._time = 0
                if looks:
                    store.play({"action": "look", "id": ident})
                    now[0] += 5             # past the fade from the previous one
                else:
                    store.set_shader(ident)
                origin = 3. * index
                renderer._last_seconds = origin
                if (instant.touches(ident) if looks else "iTouch" in catalog.load_source(str(ROOT / "shaders"), ident)):
                    origin = draw_with_two_fingers(store, renderer, now, origin)
                elif instant.uses_camera(ident) if looks else ident.startswith("cam_"):
                    start, steps = MOMENT.get(instant.shader(ident) if looks else ident, (109.4, 95))
                    ago[0] = now[0] - start
                    origin = dance(renderer, now, origin, steps)
                for frame in range(16):
                    renderer.render(frame, origin + frame / 25)
                renderer.render(62, origin + 2.5)
                error = store.state()["render"]["error"]
                if error:
                    raise RuntimeError(f"{ident}: {error}")
                glReadPixels(0, 0, W, H, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, rgba)
                if gl.glGetError():
                    raise RuntimeError(f"{ident}: pixel read failure")
                image = Image.frombytes("RGBA", (W, H), rgba.raw)
                image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")
                guardar(image, folder / f"{'look_' if looks else ''}{ident}.jpg")
                print(ident)
        finally:
            renderer._decks.liberar()


# Where the dance starts and how many steps it lasts, for the shaders that need another moment: a fast arm, or the
# person half gone.
MOMENT = {"cam_sparks": (110.85, 95), "cam_paint": (112.2, 95), "cam_disintegrate": (109.4, 32)}


def dance(renderer, now, origin, steps):
    """A shader for the camera needs somebody who has been moving for a while: trails, fire and snow come from that."""
    for step in range(steps):
        now[0] += 1 / 25
        renderer.render(step, origin + step / 25)
    return origin + steps / 25


def draw_with_two_fingers(store, renderer, now, origin):
    """A shader for the /touch page is pictured while two phones draw on it: alone it is mostly night."""
    store.touch.message({"clear": True})
    for step in range(45):
        t = step / 45
        # "b" presses first: a shader that only reads the mouse follows that finger, near the middle.
        for who, hue, x, y in (("b", .45, .5 + .24 * math.cos(t * 6.6), .6 + .2 * math.sin(t * 6.6)),
                               ("a", .93, .1 + .8 * t, .28 + .14 * math.sin(t * 10))):
            store.touch.message({"who": who, "hue": hue, "points": [{"id": 0, "x": x, "y": y, "down": True}]})
        now[0] += 1 / 25
        renderer.render(step, origin + step / 25)
    return origin + 45 / 25


def guardar(image, target):
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=86, optimize=True)
    raw = buffer.getvalue()
    if target.exists() and target.read_bytes() == raw:
        return
    with NamedTemporaryFile(dir=target.parent, prefix=f".{target.stem}-", delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(raw)
            f.close()
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
