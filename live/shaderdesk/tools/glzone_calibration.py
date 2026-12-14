#!/usr/bin/env python3
"""Check chart pixels, output isolation, crop and blackout on Mesa."""

import ctypes
from functools import partial
from pathlib import Path

from glreal import GL, H, W, glReadPixels
from decks import crear_fbo
from mesa import pbuffer
from renderer import Renderer
from show import Store
from zone_calibration_gl import _CONTOUR, _FIRST

LEFT = [[.1, .2], [.4, .2], [.4, .65], [.1, .65]]
RIGHT = [[.6, .2], [.9, .2], [.9, .65], [.6, .65]]
BLACK = (0, 0, 0, 255)
RED = (255, 0, 0, 255)


def main():
    store = Store()
    wall = {"mode": "color", "color": "#ff0000"}
    store.configure({"duration": 10, "base": {"deckA": "grid", "text": ""},
                     "outputs": [
                         {"zones": [dict(wall, name="Wall", points=LEFT), dict(wall, name="Door", points=RIGHT)]},
                         {"zones": [dict(wall, name="Wall", points=LEFT)]},
                     ]})
    with pbuffer(W, H):
        renderer = Renderer("zone chart", store, Path("neon.glsl"))
        gl = renderer._ensure_gl()
        left, right = (crear_fbo(gl, W, H)[0] for _ in range(2))
        renderer.init(W, H, [(0, partial(gl.glBindFramebuffer, gl.GL_FRAMEBUFFER, left)),
                             (1, partial(gl.glBindFramebuffer, gl.GL_FRAMEBUFFER, right))])

        def pixel(output, x, y):
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, output)
            raw = ctypes.create_string_buffer(4)
            glReadPixels(int(x * W), H - 1 - int(y * H), 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, raw)
            return tuple(raw.raw)

        renderer.render(0, 0)
        assert pixel(left, .75, .42) == pixel(right, .25, .42) == RED
        store.output({"action": "calibrate", "index": 0, "zone": 0})
        renderer.render(1, .04)
        assert pixel(left, .75, .42) == BLACK
        assert pixel(left, .25, .42) == (15, 40, 48, 255)
        assert pixel(right, .25, .42) == RED
        assert pixel(left, .103, .213) == _FIRST
        assert pixel(left, .397, .213) == _CONTOUR

        store.output({"action": "calibrate", "index": 0, "zone": 1})
        renderer.render(2, .08)
        assert pixel(left, .25, .42) == BLACK
        assert pixel(left, .75, .42) == (15, 40, 48, 255)
        store.output({"action": "set", "index": 0, "patch": {"crop": {"l": 0, "r": .3, "t": 0, "b": 0}}})
        renderer.render(3, .12)
        assert pixel(left, .75, .42) == BLACK
        store.update({"blackout": True})
        renderer.render(4, .16)
        assert pixel(left, .65, .42) == pixel(right, .25, .42) == BLACK
        store.update({"blackout": False})
        store.output({"action": "calibrate", "zone": None})
        renderer.render(5, .2)
        assert pixel(left, .25, .42) == RED
        assert renderer._zone_calibration_pass is None
        store.output({"action": "calibrate", "index": 0, "zone": "frame"})
        renderer.render(6, .24)
        assert pixel(left, .5, 0) == _CONTOUR and pixel(left, .8, 0) == BLACK
        assert pixel(right, .25, .42) == RED
        store.update({"blackout": True})
        renderer.render(7, .28)
        assert pixel(left, .5, 0) == BLACK
        assert GL.glGetError() == GL.GL_NO_ERROR
    print("OK numbered zone chart, output isolation, crop, blackout and program restore")


if __name__ == "__main__":
    main()
