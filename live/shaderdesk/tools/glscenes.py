#!/usr/bin/env python3
"""Verifica el fundido de escenas y la prioridad del blackout en Mesa."""
import argparse
import ctypes
from pathlib import Path
from unittest.mock import patch

from glreal import GL, H, W, glReadPixels
from decks import Neon, crear_fbo
from mesa import pbuffer
from renderer import Renderer
from show import Store

COLORES = {"rojo": "1.,0.,0.", "azul": "0.,0.,1.", "verde": "0.,1.,0."}


def shader(_, ident):
    return ("void mainImage(out vec4 c,in vec2 p){c=vec4(" + COLORES[ident] + ",1.);}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--default", action="store_true", help="dibuja en el pbuffer sin un FBO de salida")
    args = parser.parse_args()
    clock = [0.0]
    store = Store(clock=lambda: clock[0])
    with pbuffer(W, H), patch.object(Neon, "_cargar", shader):
        r = Renderer("prueba", store, Path("neon.glsl"))
        r.init(W, H)
        fbo = 0 if args.default else crear_fbo(r._gl, W, H)[0]
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        store.update({"deckA": "neon", "mix": 0, "text": ""})
        for name in COLORES:
            store.set_shader(name)
            store.scene({"action": "save", "name": name, "fade": 0 if name == "rojo" else 1})
        store.scene({"action": "launch", "name": "rojo"})
        rgba = ctypes.create_string_buffer(4)

        def pixel(n, t):
            clock[0] = t
            r.render(n, t)
            glReadPixels(W // 2, H // 2, 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
            assert GL.glGetError() == 0
            assert GL.glGetIntegerv(GL.GL_FRAMEBUFFER_BINDING) == fbo
            return tuple(rgba.raw[:3])

        assert pixel(0, 0) == (255, 0, 0)
        store.scene({"action": "launch", "name": "azul"})
        assert pixel(1, 0) == (255, 0, 0)
        mid = pixel(2, .5)
        assert 126 <= mid[0] <= 129 and mid[1] == 0 and 126 <= mid[2] <= 129, mid
        store.update({"blackout": True})
        assert pixel(3, .6) == (0, 0, 0)
        store.update({"blackout": False})
        assert pixel(4, 1) == (0, 0, 255)
        print("OK RGB rojo → medio %s → azul, blackout prioritario" % (mid,))
        store.scene({"action": "launch", "name": "rojo"})
        assert pixel(5, 1) == (255, 0, 0)
        store.scene({"action": "launch", "name": "azul"})
        mid = pixel(6, 1.5)
        store.scene({"action": "launch", "name": "verde"})
        assert pixel(7, 1.5) == mid
        assert pixel(8, 2.5) == (0, 255, 0)
        print("OK el siguiente cue conserva el píxel al interrumpir un fundido")


if __name__ == "__main__":
    main()
