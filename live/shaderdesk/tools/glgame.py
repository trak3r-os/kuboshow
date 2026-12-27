#!/usr/bin/env python3
"""Checks of the wall games (game_gl.py) on the real GL output.

Usage (from live/shaderdesk): python3 tools/glgame.py [--save DIR]"""
import argparse
import random
from pathlib import Path

from PIL import Image

from glreal import GL
import game_api
import game_host
import projection_zones
from decks import crear_fbo
from mesa import pbuffer
from renderer import Renderer
from show import Store

W, H = 640, 480


def rect(x, y, w, h, mode="color"):
    return {"name": mode, "mode": mode, "color": "#2040c0",
            "points": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]}


ZONES = [rect(.1 + col * .22, .15 + row * .2, .12, .12) for row in range(2) for col in range(4)]
MASK = rect(.4, .62, .2, .14, "mask")


class Wall:
    def __init__(self):
        self.t = 100.0
        self.store = Store(clock=lambda: self.t)
        self.store._doc["outputs"][0]["zones"] = projection_zones.validate_zones(ZONES + [MASK])
        self.host = self.store.game = game_host.GameHost(game_api.StoreSource(self.store), W / H,
                                                        clock=lambda: self.t, rng=random.Random(3))
        self.renderer = Renderer("game", self.store, Path("neon.glsl"))
        gl = self.renderer._ensure_gl()
        fbo, _ = crear_fbo(gl, W, H)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        self.renderer.init(W, H)
        self.frame = 0

    def draw(self, seconds=0.0):
        for _ in range(max(1, round(seconds * 30))):
            self.t += 1 / 30
            self.renderer.render(self.frame, 1.0)       # the show itself stands still
            self.frame += 1
        assert GL.glGetError() == GL.GL_NO_ERROR
        for state in (GL.GL_BLEND, GL.GL_SCISSOR_TEST, GL.GL_DEPTH_TEST):
            assert not GL.glIsEnabled(state)
        return Image.frombytes("RGBA", (W, H), bytes(GL.glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE))
                               ).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")


def at(picture, x, y):
    return picture.getpixel((int(x * W), int(y * H)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path)
    save = parser.parse_args().save

    with pbuffer(W, H):
        wall = Wall()
        before = wall.draw(.2)
        assert at(before, .13, .17)[2] > 100 > at(before, .13, .17)[0], at(before, .13, .17)      # a blue zone
        pictures = {"show": before}
        wall.store.set_performance(dict(wall.store.state()["performance"], fps=1.5))      # an old figure
        judged = wall.renderer._governor.stats
        for name in game_host.GAMES:
            wall.host.start(name)
            pictures[name] = wall.draw(4)
            assert wall.host.on, wall.host.reason
            assert pictures[name] != before
            assert max(at(pictures[name], .5, .69)) == 0, (name, "the mask", at(pictures[name], .5, .69))
        assert wall.store.state()["performance"]["fps"] != 1.5, "the desk shows the frame rate of the game"
        assert wall.renderer._governor.stats is judged, "the automatic quality of the show does not see the game"
        warm = wall.host.start("breaker") and wall.draw(2.4)
        r, g, b = at(warm, .13, .235)
        assert r > 130 and r > g > b, ("a window of the game is where its zone is", (r, g, b))
        assert max(at(warm, .27, .17)) < 90, "the wall between two windows is dark"
        wall.host.stop()
        assert wall.draw() == before, "Stop brings back exactly what was on the wall"
        assert wall.renderer._game_pass is None, "nothing of the game is kept"
        wall.host.start("pong")
        wall.draw(1)
        wall.store.update({"blackout": True})
        dark = wall.draw()
        assert not wall.host.on and max(v for _, v in dark.getextrema()) == 0, "Blackout wins"
        wall.store.update({"blackout": False})
        assert wall.draw() == before
    if save:
        save.mkdir(parents=True, exist_ok=True)
        for name, picture in pictures.items():
            picture.save(save / ("game_%s.png" % name))
    print("OK wall games: windows where the zones are, masks dark, Stop and Blackout give the wall back")


if __name__ == "__main__":
    main()
