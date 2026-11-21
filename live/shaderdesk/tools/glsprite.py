#!/usr/bin/env python3
"""Numeric checks of the sprite deck (decks_sprite.py) and the alpha blends with REAL GLES (Mesa/EGL).

Usage (from live/shaderdesk):
    python3 tools/glsprite.py [--out DIR]

Checks, with the real renderer and deck B = sprite over deck A = grid:
  - `normal` blend, mix=1: the sprite is drawn over black (corners stay black, the centre does not).
  - `over` blend, mix=1: the corners show deck A untouched and the sprite covers part of it.
  - `mask` blend: deck A shows only where the sprite has alpha (corners black).
  - flip mirrors the picture, hold + sprite_pos picks different frames, speed 0 freezes the loop.
Exit code 0 if everything passes. Images are saved to --out (default: the system temp directory)."""
import argparse
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402
from PIL import Image                   # noqa: E402

import catalog                          # noqa: E402
import glshim                           # noqa: E402
import gldecks                          # noqa: E402

failures = []


def report(ok, text):
    print(("  OK    " if ok else "  FAIL  ") + text)
    if not ok:
        failures.append(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=tempfile.gettempdir())
    args = ap.parse_args()
    names = catalog.nombres_sprite()
    if not names:
        print("no sprites in assets/sprites/ (run make_sprites.py)")
        return 1
    sprite = "dj_decks" if "dj_decks" in names else names[0]
    gl = glshim.abrir(640, 360)
    print("GL:", gl.descripcion)
    glshim.instalar_shaderbang()
    gldecks.SALIDA = args.out

    def shot(t=1.0, **params):
        base = dict(deckA="grid", deckB="sprite", sprite=sprite, mix=1.0, blend="normal",
                    sprite_play="hold", sprite_pos=0.3, sprite_speed=0.0)
        base.update(params)
        st = gldecks.nuevo_store(**base)
        banco = gldecks.Banco(gl, st)
        try:
            return banco.pintar(t)
        finally:
            banco.liberar()

    corners = lambda a: np.concatenate([a[:20, :20].reshape(-1, 3), a[-20:, -20:].reshape(-1, 3)])
    centre = lambda a: a[100:260, 200:440]

    a = shot(deckB="grid", mix=0.0)                           # deck A alone
    n = shot()
    report(corners(n).max() <= 2 and centre(n).max() > 40, "normal: sprite over black")
    o = shot(blend="over")
    report(np.abs(corners(o) - corners(a)).max() <= 2, "over: corners keep deck A")
    report(np.abs(centre(o) - centre(a)).max() > 40, "over: the sprite covers deck A")
    m = shot(blend="mask")
    report(corners(m).max() <= 2 and centre(m).max() > 20, "mask: A visible only inside the sprite")
    f0, f1 = shot(), shot(sprite_flip=True)
    report(np.abs(f1 - f0[:, ::-1]).max() <= 3 and np.abs(f1 - f0).max() > 40, "flip mirrors the picture")
    p0, p1 = shot(sprite_pos=0.0), shot(sprite_pos=0.6)
    report(np.abs(p0 - p1).max() > 30, "sprite_pos picks different frames in hold")
    s1, s2 = shot(t=1.0, sprite_play="loop"), shot(t=2.3, sprite_play="loop")
    report(np.abs(s1 - s2).max() <= 3, "speed 0 freezes the loop")
    big, small = shot(sprite_scale=1.2), shot(sprite_scale=0.4)
    report((big.sum(axis=2) > 60).sum() > 2 * (small.sum(axis=2) > 60).sum(), "scale grows the sprite")
    gldecks.guardar("sprite_checks.png", n, o, m, f1)
    print("images:", os.path.join(args.out, "sprite_checks.png"))
    print("result:", "all passed" if not failures else "%d failed" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
