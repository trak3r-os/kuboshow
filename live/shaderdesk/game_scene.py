"""What a wall game wants on the wall in one frame: the light of each window and an ordered list of shapes.

game_gl.py draws it with two small programs; nothing here touches GL, so the games can be tested without it.
An item is 16 numbers, four vec4s of the shader: (a) place, (b) radius, glow, kind, solid, (c) colour, (d) uv."""
from functools import lru_cache

import game_font
from banner_qr import qr_matrix

CAPSULE, GLYPH, QR, PANEL, HALO = 0, 1, 2, 3, 4
BURST_SPARKS = 40
MAX_ITEMS, MAX_BURSTS = 360, 24


code = lru_cache(maxsize=2)(qr_matrix)      # the QR of an address takes a moment: made once


def rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))


WHITE = (1.0, 1.0, 1.0)


class Scene:
    def __init__(self, field):
        self.field = field
        n = len(field.windows)
        self.colour = [(1.0, .72, .36)] * n     # lamp light of a building at night
        self.lit = [0.0] * n
        self.flash = [0.0] * n
        self.crack = [0.0] * n
        self.edge = [(.35, .55, .9)] * n
        self.items = []
        self.bursts = []
        self.qr = None              # the address the QR item shows
        self.shake = (0.0, 0.0)

    def _item(self, *values):
        if len(self.items) < MAX_ITEMS:
            self.items.append(values)

    def line(self, x0, y0, x1, y1, radius, colour, alpha=1.0, glow=0.0, solid=1.0):
        self._item(x0, y0, x1, y1, radius, glow, CAPSULE, solid, *colour, alpha, 0, 0, 0, 0)

    def dot(self, x, y, radius, colour, alpha=1.0, glow=0.0, solid=1.0):
        self.line(x, y, x, y, radius, colour, alpha, glow, solid)

    def halos(self, reach=.065):
        """The light each window spills on the wall around it, under everything else."""
        under = []
        for i, window in enumerate(self.field.windows):
            strength = .36 * self.lit[i] + .7 * self.flash[i]
            if strength > .01:
                white = min(1.0, self.flash[i])
                colour = [c + (w - c) * white for c, w in zip(self.colour[i], (1.0, .9, .72))]
                under.append((window.x0, window.y0, window.x1, window.y1, reach, 0, HALO, 0,
                              *colour, min(1.0, strength), 0, 0, 0, 0))
        self.items[:0] = under

    def panel(self, x0, y0, x1, y1, radius, colour=(.02, .03, .06), alpha=.82):
        self._item(x0, y0, x1, y1, radius, 0, PANEL, 1, *colour, alpha, 0, 0, 0, 0)

    def qr_code(self, x0, y0, x1, y1, url, alpha=1.0):
        self.qr = url
        self._item(x0, y0, x1, y1, 0, 0, QR, 1, 1, 1, 1, alpha, 0, 0, 1, 1)

    def text(self, value, x, y, height, colour=WHITE, alpha=1.0, align="center", glow=.7):
        for x0, y0, x1, y1, u0, v0, u1, v1 in game_font.layout(value, x, y, height, align):
            self._item(x0, y0, x1, y1, 0, glow, GLYPH, 1, *colour, alpha, u0, v0, u1, v1)

    def burst(self, x, y, age, life, colour, seed, speed, gravity, count=BURST_SPARKS):
        if len(self.bursts) < MAX_BURSTS and 0 <= age < life:
            self.bursts.append((x, y, age, life, seed, speed, 9, gravity, *colour, 1.0, count, 0, 0, 0))
