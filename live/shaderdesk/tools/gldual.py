#!/usr/bin/env python3
"""Comprueba dos salidas independientes con un solo dibujo del deck en Mesa."""
import ctypes
from functools import partial
from pathlib import Path
from unittest.mock import patch

from glreal import GL, H, W, glReadPixels
from decks import Neon, crear_fbo
from dual_drm import _layout, blit_output
from mesa import pbuffer
from renderer import Renderer
from show import Store

SOLIDO = "void mainImage(out vec4 c, in vec2 p) { c = vec4(.8, .8, .8, 1.); }"


def main():
    store = Store()
    _layout(store)
    store.update({"deckA": "neon", "mix": 0, "text": ""})
    with pbuffer(W, H), patch.object(Neon, "_cargar", return_value=SOLIDO):
        renderer = Renderer("prueba dual", store, Path("neon.glsl"))
        gl = renderer._ensure_gl()
        left, right = (crear_fbo(gl, W, H)[0] for _ in range(2))
        renderer.init(W, H, [(0, partial(gl.glBindFramebuffer, gl.GL_FRAMEBUFFER, left)),
                             (1, partial(gl.glBindFramebuffer, gl.GL_FRAMEBUFFER, right))])

        def pixel(fbo, x):
            raw = ctypes.create_string_buffer(4)
            GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
            glReadPixels(x, H // 2, 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, raw)
            assert GL.glGetError() == GL.GL_NO_ERROR
            return raw.raw[0]

        x_left = int(.95 * W)
        x_right = int(.05 * W)
        with patch.object(renderer._decks, "renderizar", wraps=renderer._decks.renderizar) as deck:
            renderer.render(0, 0)
            assert deck.call_count == 1
        left_blend = pixel(left, x_left)
        right_blend = pixel(right, x_right)
        assert 90 < left_blend < 115 and 90 < right_blend < 115
        assert abs(left_blend + right_blend - 204) <= 2

        points = [[.08, 0]] * 9
        store.output({"action": "set", "index": 1, "patch": {"warp": {"cols": 3, "rows": 3, "points": points}}})
        renderer.render(1, .04)
        assert pixel(left, x_left) == left_blend
        assert pixel(right, x_right) == 0
        assert pixel(right, W // 2) == 204

        store.output({"action": "set", "index": 1, "patch": {"enabled": False}})
        renderer.render(2, .08)
        assert pixel(left, W // 2) == 204
        assert pixel(right, W // 2) == 0
        scaled = crear_fbo(gl, W, H)[0]
        blit_output(gl, left, scaled, (W, H), (W, H))
        assert pixel(scaled, W // 2) == 204
    print("OK dos superficies, un deck, suma de solape y malla independiente")


if __name__ == "__main__":
    main()
