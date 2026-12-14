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
        square = [[.2, .2], [.6, .2], [.6, .7], [.2, .7]]

        def show(outline, frame, color="#ffffff"):
            store.output({"action": "set", "index": 0, "patch": {"testPattern": False, "zones": [
                {"mode": "outline", "color": color, "points": square, "outline": outline}]}})
            renderer.render(frame, frame * .04)

        # Half-pixel strokes on a pixel boundary should illuminate both adjacent samples.
        show({"width": .5}, 4)
        assert 120 <= pixel(.2, .45)[0] <= 135
        assert 120 <= pixel(.2 - 1 / W, .45)[0] <= 135
        # Feather fades inward in projector pixels. A mask always stays fully black.
        for feather in (0, 10, 0):
            store.output({"action": "set", "index": 0, "patch": {"zones": [
                {"mode": "color", "points": square, "feather": feather},
                {"mode": "mask", "points": [[.3,.3],[.4,.3],[.4,.5],[.3,.5]], "feather": 10}]}})
            renderer.render(4, .16)
            assert pixel(.2 - 1 / W, .45) == BLACK and pixel(.3, .4) == BLACK
            assert pixel(.25, .45)[0] == 255
            if not feather:
                assert pixel(.2, .45)[0] == 255
            else:
                assert pixel(.2, .45)[0] <= 3
                assert 130 < pixel(.2 + 5 / W, .45)[0] < 160

        show({"halo": 20, "glow": .5}, 4)
        assert pixel(.2, .45)[0] >= 250 and pixel(.6, .45)[0] >= 250
        assert 0 < pixel(.2 - 10 / W, .45)[0] < 250 and pixel(.2 - 60 / W, .45) == BLACK
        assert pixel(.4, .45) == BLACK
        # Chase: the comet sits just behind phase .5 (the lower right corner); the far side is dimmed to 12%.
        show({"style": "chase", "speed": 0, "phase": .5, "length": .3}, 5)
        assert pixel(.6, .579)[0] >= 150 and 20 <= pixel(.24, .2)[0] <= 40
        # Draw: phase .2 = the pen is 40% round the contour, so the start is drawn and the far side is not yet.
        show({"style": "draw", "speed": 0, "phase": .2}, 6)
        assert pixel(.3, .2)[0] >= 250 and pixel(.2, .6) == BLACK
        # Contour loop: no erase. Pen 60% round at phase .3 (hold .5), whole figure lit while holding at phase .8.
        show({"style": "trace", "speed": 0, "phase": .3, "hold": .5}, 6)
        assert pixel(.6, .45)[0] >= 250 and pixel(.2, .45) == BLACK
        show({"style": "trace", "speed": 0, "phase": .8, "hold": .5}, 6)
        assert pixel(.3, .2)[0] >= 250 and pixel(.2, .45)[0] >= 250
        # Draw and erase with hold .5: drawing ends at .25, hold to .75, then the start is wiped first.
        show({"style": "draw", "speed": 0, "phase": .5, "hold": .5}, 6)
        assert pixel(.3, .2)[0] >= 250 and pixel(.2, .45)[0] >= 250
        show({"style": "draw", "speed": 0, "phase": .8, "hold": .5}, 6)
        assert pixel(.3, .2) == BLACK and pixel(.2, .45)[0] >= 250
        for style in ("dashes", "lightning", "echo", "sparkle", "rainbow"):
            show({"style": style, "phase": .3}, 7, "#ff8000")
            assert GL.glGetError() == GL.GL_NO_ERROR, style

        # Switching an existing polygon from a fill to an outline must update its arc uniforms.
        store.output({"action": "set", "index": 0, "patch": {"zones": [
            {"mode": "color", "color": "#000000", "points": square}]}})
        renderer.render(8, .32)
        show({"style": "chase", "speed": 0, "phase": .16, "length": .12}, 9)
        assert pixel(.4, .201)[0] > 160
        assert GL.glGetError() == GL.GL_NO_ERROR

        # A scheduled outline can animate a fill zone and project only its halo outside the zone.
        store.output({"action": "set", "index": 0, "patch": {"zones": [
            {"mode": "color", "color": "#000000", "points": square, "acts": [
                {"start": 1, "end": 4, "content": "outline", "color": "#00dfff",
                 "outline": {"style": "chase", "phase": .16, "speed": .5, "length": .12, "halo": 20}},
            ]}]}})
        store.transport({"action": "seek", "position": 1})
        renderer.render(10, .40)
        assert pixel(.4, .201)[2] >= 200
        assert pixel(.4, .2 - 10 / H)[2] > 60
        assert pixel(.4, .45) == BLACK
        store.transport({"action": "seek", "position": 1.5})
        renderer.render(11, .44)
        assert 15 < pixel(.4, .201)[2] < 45
        store.transport({"action": "seek", "position": 4})
        renderer.render(12, .48)
        assert pixel(.4, .201) == BLACK and pixel(.4, .2 - 10 / H) == BLACK

        store.output({"action": "set", "index": 0, "patch": {"zones": [], "testPattern": False}})
        renderer.render(13, .52)
        assert abs(pixel(.25, .23)[0] - 64) <= 2
        assert GL.glGetError() == GL.GL_NO_ERROR
    print("OK polygon clipping, masks, scene region, per-zone shader, brightness, pulse, outline styles, grid and blackout.")


if __name__ == "__main__":
    main()
