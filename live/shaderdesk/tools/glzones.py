#!/usr/bin/env python3
"""Check projection zones by sampling the real GLES output on Mesa."""

import ctypes
from pathlib import Path
from unittest.mock import patch

from glreal import GL, H, W, glReadPixels
from decks import Neon, crear_fbo
from mesa import pbuffer
from renderer import Renderer
from show import Store

RAMP = """void mainImage(out vec4 c, in vec2 p) {
    c = vec4(p.x / iResolution.x, 0., 0., 1.);
}"""
SOLID = """void mainImage(out vec4 c, in vec2 p) {
    c = vec4(0., 1., 0., 1.);
}"""
BLACK = (0, 0, 0, 255)


def main():
    store = Store()
    store.configure({"duration": 8, "base": {"deckA": "neon", "mix": 0, "text": ""},
                     "outputs": [{"zones": [
                        {"mode": "mask", "points": [[.2, .62], [.3, .62], [.26, .72], [.3, .82], [.2, .82]]},
                        {"mode": "color", "color": "#ff8000", "points": [[.1, .4], [.9, .4], [.9, .9], [.1, .9]],
                         "keys": [{"t": 0, "value": 1}, {"t": 4, "value": 0}]},
                        {"mode": "pulse", "color": "#0000ff", "period": 4,
                         "points": [[.1, .4], [.5, .1], [.9, .4]]},
                        {"mode": "shader", "shader": "solid_green", "points": [[.1, .92], [.3, .92], [.3, .99], [.1, .99]]},
                        {"mode": "scene", "points": [[.62, .56], [.85, .56], [.85, .84], [.62, .84]],
                         "source": {"x": .5, "y": 0, "w": .5, "h": 1}},
                     ]}]})
    sources = {"solid_green": SOLID}
    with pbuffer(W, H), patch.object(Neon, "_cargar", side_effect=lambda ident: sources.get(ident, RAMP)):
        renderer = Renderer("zones", store, Path("neon.glsl"))
        gl = renderer._ensure_gl()
        fbo, _ = crear_fbo(gl, W, H)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        renderer.init(W, H)

        def pixel(x, y):
            sample = ctypes.create_string_buffer(4)
            glReadPixels(int(x * W), H - 1 - int(y * H), 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, sample)
            return tuple(sample.raw)

        store.transport({"action": "seek", "position": 2})
        renderer.render(0, 0)
        assert pixel(.5, .23) == (0, 0, 255, 255)
        assert pixel(.18, .23) == BLACK
        assert all(abs(a - b) <= 1 for a, b in zip(pixel(.47, .56), (128, 64, 0, 255)))
        assert pixel(.23, .72) == BLACK
        assert pixel(.28, .72)[0] >= 127
        assert abs(pixel(.735, .7)[0] - 191) <= 2
        assert pixel(.2, .95) == (0, 255, 0, 255) and pixel(.2, .91) == BLACK

        store.output({"action": "set", "index": 0, "patch": {"testPattern": True}})
        renderer.render(1, .04)
        assert pixel(.23, .72) == BLACK
        assert pixel(.18, .23) == BLACK
        store.update({"blackout": True})
        renderer.render(2, .08)
        assert pixel(.5, .23) == BLACK
        assert pixel(.47, .56) == BLACK
        assert pixel(.2, .95) == BLACK

        store.update({"blackout": False, "grain": .3})
        renderer.render(3, .12)
        assert pixel(.23, .72) == BLACK
        store.update({"grain": 0})
        store.output({"action": "set", "index": 0, "patch": {"zones": [], "testPattern": False}})
        renderer.render(4, .16)
        assert abs(pixel(.25, .23)[0] - 64) <= 2
        assert GL.glGetError() == GL.GL_NO_ERROR
    print("OK polygon clipping, masks, scene region, per-zone shader, brightness, pulse, grid and blackout.")


if __name__ == "__main__":
    main()
