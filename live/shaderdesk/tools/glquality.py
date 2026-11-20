#!/usr/bin/env python3
"""Verifica resolución interna, MSAA y profundidad del texto con Mesa."""
import ctypes
from pathlib import Path
from unittest.mock import patch

from glreal import GL, W, H, glReadPixels
from decks import Neon
from mesa import pbuffer
from renderer import Renderer
from show import Store

SHADER = "void mainImage(out vec4 c,in vec2 p){c=vec4(iResolution.x/640.,0.,0.,1.);}"


def main():
    store = Store()
    with pbuffer(W, H), patch.object(Neon, "_cargar", return_value=SHADER):
        r = Renderer("prueba", store, Path("neon.glsl"))
        r.init(W, H)
        store.update({"text": ""})
        rgba = ctypes.create_string_buffer(4)

        def rojo(n):
            r.render(n, n / 25)
            glReadPixels(W // 2, H // 2, 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
            assert GL.glGetError() == GL.GL_NO_ERROR
            return rgba.raw[0]

        assert rojo(0) == 255
        store.quality({"scale": .5, "msaa": 0, "textDepth": .5})
        media = rojo(1)
        assert media in (127, 128), media
        store.update({"deckA": "text", "text": "Mesa", "depth": .6})
        r.render(2, .08)
        text = r._decks._ent["text"].inst
        assert text.escena.muestras == 0
        assert text._clave[1] == .3
        assert GL.glGetError() == GL.GL_NO_ERROR
        print("OK 640×360 → 320×180, rojo 255 → %s, MSAA 0, texto .6 → .3" % media)


if __name__ == "__main__":
    main()
