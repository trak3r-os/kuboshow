#!/usr/bin/env python3
"""Checks of the text and logo over the picture (overlay_gl.py, OutputPass.draw_overlay) on the real GL output.

Usage (from live/shaderdesk): python3 tools/gloverlay.py [--save DIR]"""
import argparse
import ctypes
import io
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from glreal import GL, glReadPixels
import overlay_raster
import user_images
from decks import Neon, crear_fbo
from mesa import pbuffer
from renderer import Renderer
from show import Store

W, H = 640, 480
DARK = """void mainImage(out vec4 c, in vec2 p) {
    vec2 u = p / iResolution.xy; c = vec4(.02, .1 * u.x, .1 * u.y, 1.); }"""
ALL = [[0, 0], [1, 0], [1, 1], [0, 1]]


class Desk:
    """The renderer with its real Store, drawing into a framebuffer of W x H."""

    def __init__(self, store):
        self.store = store
        self.renderer = Renderer("overlay", store, Path("neon.glsl"))
        gl = self.renderer._ensure_gl()
        fbo, _ = crear_fbo(gl, W, H)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        self.renderer.init(W, H)
        self.frame, self.time = 0, 0.0

    def draw(self, dt=.04):
        self.time += dt
        self.renderer.render(self.frame, self.time)
        self.frame += 1
        assert GL.glGetError() == GL.GL_NO_ERROR
        assert not GL.glIsEnabled(GL.GL_BLEND) and not GL.glIsEnabled(GL.GL_SCISSOR_TEST)
        return self.grab()

    def settle(self):
        """Let the pictures be made and the fades finish."""
        for _ in range(200):
            self.draw()
            layer = self.renderer._overlay
            if layer is None or all(slot.job is None for slot in layer.slots):
                break
            time.sleep(.01)
        for _ in range(3):
            self.draw(.2)
        return self.draw(0)

    def grab(self):
        data = ctypes.create_string_buffer(W * H * 4)
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        return data.raw


def lit(picture, above=200):
    """Box (left, top, right, bottom), y downwards, of the pixels with a red channel over `above`."""
    xs, ys = [], []
    for y in range(H):
        row = picture[(H - 1 - y) * W * 4:(H - y) * W * 4:4]
        hit = [x for x, value in enumerate(row) if value > above]
        if hit:
            xs += hit[0], hit[-1]
            ys.append(y)
    return (min(xs), ys[0], max(xs), ys[-1]) if xs else None


def changed(a, b):
    xs, ys = [], []
    for y in range(H):
        start, end = (H - 1 - y) * W * 4, (H - y) * W * 4
        if a[start:end] != b[start:end]:
            hit = [i // 4 for i in range(end - start) if a[start + i] != b[start + i]]
            xs += hit[0], hit[-1]
            ys.append(y)
    return (min(xs), ys[0], max(xs), ys[-1]) if xs else None


@contextmanager
def desk():
    store = Store()
    with pbuffer(W, H), patch.object(Neon, "_cargar", return_value=DARK):
        store.update({"speed": 0.0, "text": ""})
        yield store, Desk(store)


def save(folder, name, picture):
    if folder:
        Image.frombytes("RGBA", (W, H), picture).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB").save(
            Path(folder) / (name + ".png"))


def check(folder):
    with tempfile.TemporaryDirectory() as data:
        user_images.set_dir(data)
        buffer = io.BytesIO()
        Image.new("RGBA", (200, 100), (255, 40, 40, 255)).save(buffer, "PNG")
        buffer.seek(0)
        logo = user_images.upload("red.png", buffer, len(buffer.getvalue()))["id"]
        try:
            run(folder, logo)
        finally:
            user_images.set_dir(None)


def run(folder, logo):
    words = {"text": "PEÑA ÁGIL\nfiesta", "shown": True, "size": .1, "y": .8}
    with desk() as (store, out):
        plain = out.draw()
        store.overlay({"text": dict(words, shown=False), "logo": {"image": logo}})
        assert out.settle() == plain, "a hidden overlay changes nothing"
        store.overlay({"text": {"shown": True}})
        half = out.draw(.15)
        full = out.settle()
        box = changed(plain, full)
        assert box and box[1] > H * .5 and lit(full)[1] > H * .5, box
        assert 0 < max(half[0::4]) < max(full[0::4]), "it fades in"
        save(folder, "text", full)
        store.update({"blackout": True})
        assert out.draw() == b"\0\0\0\xff" * (W * H), "blackout hides it"
        store.update({"blackout": False})
        assert out.draw() == full
        print("  OK show, hide, fade, blackout")

        store.update({"freeze": True})
        out.draw()
        assert out.draw() == full
        store.overlay({"text": {"shown": False}})
        assert out.settle() == plain, "the text can be taken off a frozen picture"
        store.overlay({"text": {"shown": True}})
        assert out.settle() == full
        store.update({"freeze": False})
        print("  OK over a frozen picture")

        store.overlay({"logo": {"shown": True}})
        with_logo = out.settle()
        left, top, right, bottom = changed(full, with_logo)
        assert left > W * .6 and bottom < H * .4, "the logo starts in the top right corner"
        assert lit(with_logo)[1] < H * .1 and right < W - 4 and top > 0
        save(folder, "logo", with_logo)
        store.overlay({"logo": {"x": 0, "y": 1}})
        moved = out.settle()
        box = changed(full, moved)
        assert box[2] < W * .4 and box[3] > H * .8, box
        store.overlay({"logo": None})
        assert out.settle() == full
        print("  OK logo, corner, moving, removing")

        store.preview.set_enabled(True)
        for _ in range(12):
            out.draw()
        for _ in range(100):
            if store.preview.jpeg():
                break
            time.sleep(.01)
        seen = Image.open(io.BytesIO(store.preview.jpeg())).convert("L")
        assert seen.crop((0, seen.height // 2, seen.width, seen.height)).getextrema()[1] > 200
        store.preview.set_enabled(False)
        print("  OK the monitor shows it")

        store.overlay({"text": dict(words, x=0, y=1)})
        store.output({"action": "set", "index": 0, "patch": {"crop": {"l": .2, "r": 0, "t": 0, "b": .25}}})
        cropped = out.settle()
        box = lit(cropped)
        assert box[0] >= W * .2 and box[3] < H * .75, box
        store.output({"action": "set", "index": 0, "patch": {
            "crop": {"l": 0, "r": 0, "t": 0, "b": 0}, "corners": [[.2, .1], [-.2, .1], [-.2, -.1], [.2, -.1]]}})
        cornered = out.settle()
        box = lit(cornered)
        assert box[0] >= W * .19 and box[2] <= W * .81 and box[3] <= H * .91, box
        save(folder, "corners", cornered)
        store.output({"action": "set", "index": 0, "patch": {"corners": [[0, 0]] * 4}})
        flat = out.settle()
        store.output({"action": "set", "index": 0, "patch": {"warp": {
            "cols": 3, "rows": 3, "points": [[0, 0]] * 6 + [[0, 0], [0, -.12], [0, 0]]}}})
        bent = out.settle()
        assert lit(bent) and changed(flat, bent) and lit(bent)[3] < lit(flat)[3], (lit(flat), lit(bent))
        save(folder, "warp", bent)
        store.output({"action": "set", "index": 0, "patch": {"warp": None}})
        print("  OK crop, corners and mesh")

        acts = [{"start": 0, "end": 60, "content": "image", "media": "plasma"}]
        store.output({"action": "set", "index": 0, "patch": {"zones": [
            {"mode": "scene", "points": ALL},
            {"mode": "color", "color": "#000000", "points": [[.1, .1], [.5, .1], [.5, .4], [.1, .4]], "acts": acts},
            {"mode": "mask", "points": [[0, .5], [1, .5], [1, 1], [0, 1]]}]}})
        store.overlay({"text": {"shown": False}})
        zoned = out.settle()
        store.overlay({"text": dict(words, x=.5, y=.8)})
        over = out.settle()
        box = changed(zoned, over)
        assert box and box[1] > H * .5, "it lies over the zones, masks included"
        save(folder, "zones", over)
        store.overlay({"text": {"shown": False}})
        assert out.settle() == zoned, "the pictures of the zones are drawn as before"
        store.output({"action": "set", "index": 0, "patch": {"zones": []}})
        print("  OK over zones")

        store.overlay({"text": dict(words, shown=True)})
        store.scene({"action": "save", "name": "with"})
        store.overlay({"text": {"shown": False}})
        store.scene({"action": "save", "name": "without"})
        store.scene({"action": "launch", "name": "with"})
        shown = out.settle()
        store.scene({"action": "next"})
        assert out.settle() != shown and not lit(out.grab())
        store.scene({"action": "previous"})
        assert out.settle() == shown
        store.overlay({"text": None})
        for _ in range(20):
            out.draw(.1)
        print("  OK two scenes and Next")

    # A ticker cut into several textures looks the same as one drawn in a single texture.
    pictures = []
    for tile in (16384, 512):
        with patch.object(overlay_raster, "TILE", tile), desk() as (store, out):
            store.overlay({"text": {"text": "Ñandú corre por la plaza del pueblo " * 4, "scroll": True, "look": "bar",
                                    "shown": True, "speed": .6, "size": .1}})
            out.settle()
            taken = []
            for _ in range(8):
                out.renderer._overlay.slots[0].sprite.run += 171.3
                taken.append(out.draw(0))
            pieces = len(out.renderer._overlay.slots[0].sprite.textures)
            assert pieces == (1 if tile == 16384 else pieces) and (tile == 16384 or pieces > 3), pieces
            pictures.append(taken)
            save(folder, "ticker%d" % tile, taken[2])
    worst = max(abs(a - b) for one, other in zip(*pictures) for a, b in zip(one, other))
    assert worst <= 2, worst
    assert len(set(pictures[0])) == len(pictures[0]), "it moves"
    print("  OK ticker, no seams (largest difference %d)" % worst)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", help="directory for pictures of what was checked")
    args = parser.parse_args()
    check(args.save)
    print("ALL OK")


if __name__ == "__main__":
    main()
