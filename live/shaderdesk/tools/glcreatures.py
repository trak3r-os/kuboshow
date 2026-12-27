#!/usr/bin/env python3
"""Checks of the creatures on the wall (creatures.py, creatures_sim.py, creatures_gl.py) on the real GL output.

Usage (from live/shaderdesk): python3 tools/glcreatures.py [--save DIR] [--cost]
--save writes a picture of every world; --cost prints what a frame takes with 0, 8 and 32 creatures."""
import argparse
import base64
import ctypes
import io
import random
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from glreal import GL, glReadPixels
import creatures
from decks import Neon, crear_fbo
from mesa import pbuffer
from renderer import Renderer
from show import Store

W, H = 800, 600
FRAMES = 120
DARK = """void mainImage(out vec4 c, in vec2 p) {
    vec2 u = p / iResolution.xy; c = vec4(.3 * u.x, .1, .3 * u.y, 1.); }"""
WINDOWS = [[[.12, .22], [.30, .22], [.30, .52], [.12, .52]], [[.42, .22], [.60, .22], [.60, .52], [.42, .52]],
           [[.72, .34], [.88, .34], [.88, .74], [.72, .74]]]


class FakeNet:
    def qr_url(self):
        return "http://10.42.0.1:8090"

    def snapshot(self):
        return {"urls": [{"kind": "hotspot", "url": self.qr_url()}]}

    def lines(self):
        return []


def drawing(rng, kind=None):
    """A guest's picture as the phone would send it, made with Pillow."""
    kind = kind or rng.choice(creatures.KINDS)
    image = Image.new("RGBA", (128, 128))
    draw = ImageDraw.Draw(image)
    colour = tuple(rng.randrange(60, 256) for _ in range(3))
    draw.ellipse((16, 30, 112, 100), fill=colour + (255,), outline=(20, 20, 40, 255), width=4)
    draw.ellipse((78, 46, 96, 64), fill=(255, 255, 255, 255), outline=(20, 20, 40, 255), width=3)
    draw.ellipse((85, 52, 93, 60), fill=(20, 20, 40, 255))
    for _ in range(6):
        x, y = rng.randrange(28, 80), rng.randrange(40, 86)
        draw.ellipse((x, y, x + 10, y + 10), fill=tuple(rng.randrange(256) for _ in range(3)) + (255,))
    out = io.BytesIO()
    image.save(out, "PNG")
    return kind, "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


class Wall:
    """The renderer with its real Store, drawing into a framebuffer of W x H."""

    def __init__(self, data):
        self.store = Store(data=data)
        self.store.netinfo = FakeNet()
        self.now = [100.0]
        self.tank = self.store.creatures = creatures.Tank(data, clock=lambda: self.now[0])
        self.renderer = Renderer("creatures", self.store, Path("neon.glsl"))
        gl = self.renderer._ensure_gl()
        self.fbo, _ = crear_fbo(gl, W, H)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self.fbo)
        self.renderer.init(W, H)
        self.frame, self.time = 0, 0.0
        self.rng = random.Random(7)

    def add(self, count, kinds=None):
        for n in range(count):
            self.now[0] += 20
            kind, url = drawing(self.rng, kinds and kinds[n % len(kinds)])
            self.tank.submit("10.0.0.%d" % (self.frame % 200 + n), {"phone": "phone%08d" % n, "kind": kind, "image": url})

    def draw(self, dt=.04, check=True):
        self.time += dt
        self.renderer.render(self.frame, self.time)
        self.frame += 1
        if check:
            assert GL.glGetError() == GL.GL_NO_ERROR
            assert not GL.glIsEnabled(GL.GL_BLEND) and not GL.glIsEnabled(GL.GL_SCISSOR_TEST)
            assert not self.renderer._creatures_failed

    def run(self, seconds, dt=.1):              # the longest step the layer takes: software GL is slow
        for _ in range(int(seconds / dt)):
            self.draw(dt)

    def grab(self):
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self.fbo)
        data = ctypes.create_string_buffer(W * H * 4)
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        return data.raw

    def image(self):
        return Image.frombytes("RGBA", (W, H), self.grab()).transpose(Image.FLIP_TOP_BOTTOM).convert("RGB")


def brightness(picture):
    return sum(picture[0::97]) / len(picture[0::97])


def checks(save):
    with tempfile.TemporaryDirectory() as data:
        wall = Wall(data)
        tank = wall.tank
        wall.store.output({"action": "set", "index": 0, "patch": {"testPattern": False, "zones": []}})
        wall.run(.3, .04)
        wall.draw(0)
        before = wall.grab()
        assert wall.renderer._creatures is None, "no layer while the creatures are off"

        tank.command({"action": "auto", "on": True})
        for world in creatures.WORLDS:
            tank.command({"action": "start", "world": world})
            if world == "aquarium":
                wall.run(9)
                if save:
                    wall.image().save(save / "aquarium-ours.png")
                wall.add(8, ("fish", "fish", "jellyfish", "butterfly", "monster", "rocket", "blank", "bird"))
            wall.run(8)
            assert wall.renderer._creatures.alpha == 1.0
            picture = wall.grab()
            assert picture != before and brightness(picture) > 20, world
            if save:
                wall.image().save(save / (world + ".png"))
            covered = wall.renderer._creatures.covers(wall.store.snapshot(), tank)
            assert covered == (world != "top"), world

        # blackout wins, and the creatures come back after it
        wall.store.update({"blackout": True})
        wall.draw()
        assert max(wall.grab()[0::4]) == 0, "blackout is black"
        wall.store.update({"blackout": False})
        wall.run(.3)
        assert brightness(wall.grab()) > 20

        # the windows of the building: in each world and over the picture, with a zone cut out
        zones = [{"mode": "color", "color": "#000000", "points": points, "name": "Window %d" % (n + 1)}
                 for n, points in enumerate(WINDOWS)]
        zones.append({"mode": "mask", "points": [[.0, .0], [.08, .0], [.08, .2]], "name": "cut"})
        wall.store.output({"action": "set", "index": 0, "patch": {"testPattern": False, "zones": zones}})
        for world in ("aquarium", "night", "jungle"):
            tank.command({"action": "start", "world": world})
            wall.run(10)
            picture = wall.image()
            assert max(picture.getpixel((48, 20))) == 0, "a mask stays dark"
            if save:
                picture.save(save / (world + "-building.png"))
        assert len(wall.renderer._creatures.sim.windows) == 3

        # a crowd
        wall.add(32)
        tank.command({"action": "start", "world": "aquarium"})
        wall.run(14)
        assert len(tank.wall) == creatures.MAX_WALL
        sim = wall.renderer._creatures.sim
        assert len([a for a in sim.actors if a.leaving is None]) == creatures.MAX_WALL, "ours have left"
        assert all(-.3 < a.x < sim.aspect + .3 and -.3 < a.y < 1.2 for a in sim.actors)
        if save:
            wall.image().save(save / "crowd.png")

        # stop: exactly what was there before
        wall.store.output({"action": "set", "index": 0, "patch": {"zones": []}})
        tank.command({"action": "stop"})
        wall.run(1.5)
        assert wall.renderer._creatures is None, "released"
        wall.draw(0)
        assert wall.grab() == before, "stop gives back exactly the picture that was there"
        print("GL creatures: OK")


def cost():
    """Milliseconds of a frame on this machine (the Pi is many times slower: see the notes)."""
    with tempfile.TemporaryDirectory() as data:
        wall = Wall(data)
        wall.draw()
        _frames(wall, "no creatures: the show alone")
    for count in (0, 8, 32):
        for world in ("aquarium", "night", "jungle", "top"):
            with tempfile.TemporaryDirectory() as data, patch.object(creatures.Tank, "own", lambda self: []):
                wall = Wall(data)
                wall.tank.command({"action": "auto", "on": True})
                wall.add(count)
                wall.tank.command({"action": "start", "world": world})
                wall.run(3)
                sim = wall.renderer._creatures.sim
                assert len(sim.actors) == count
                _frames(wall, "%-9s %2d creatures" % (world, count))
                begin = time.perf_counter()
                for _ in range(FRAMES):
                    sim.step(1 / 30, world, sim.aspect, sim.windows)
                    sim.bodies()
                print("%24s of which moving them %4.2f ms" % ("", (time.perf_counter() - begin) * 1000 / FRAMES))


def _frames(wall, label):
    GL.glFinish()
    start = time.perf_counter()
    for _ in range(FRAMES):
        wall.draw(1 / 30, check=False)
        GL.glFinish()
    print("%s: %5.2f ms a frame" % (label, (time.perf_counter() - start) * 1000 / FRAMES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--cost", action="store_true")
    args = parser.parse_args()
    if args.save:
        args.save.mkdir(parents=True, exist_ok=True)
    with pbuffer(W, H), patch.object(Neon, "_cargar", return_value=DARK):
        if args.cost:
            cost()
        else:
            checks(args.save)


if __name__ == "__main__":
    main()
