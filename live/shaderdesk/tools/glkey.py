#!/usr/bin/env python3
"""Numeric checks of the chroma / luma key of the image and video decks with REAL GLES (Mesa/EGL).

Usage (from live/shaderdesk):
    python3 tools/glkey.py [--out DIR]

A synthetic picture replaces the asset (green screen with a red square, and a black screen with a
white square) and the texture deck is drawn as deck B over deck A = grid:
  - key off: the deck stays opaque, exactly as before (no keying).
  - chroma + over: the green screen shows deck A, the red square stays.
  - key_hue away from green keys nothing; key_invert swaps the matte.
  - luma: the dark background goes transparent; key_invert keeps only the dark part.
  - mask blend: deck A shows only through the keyed subject.
Exit code 0 if everything passes."""
import argparse
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402

import decks                            # noqa: E402,F401  (loads the optional decks first)
import decks_texture as dt              # noqa: E402
import glshim                           # noqa: E402
import gldecks                          # noqa: E402

failures = []
W, H = 640, 360


def report(ok, text):
    print(("  OK    " if ok else "  FAIL  ") + text)
    if not ok:
        failures.append(text)


def picture(bg, fg):
    a = np.zeros((H, W, 4), np.uint8)
    a[..., :3], a[..., 3] = bg, 255
    a[110:250, 220:420, :3] = fg
    return a


class Img:
    def __init__(self, tex):
        self.tex, self.ancho, self.alto = tex, W, H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=tempfile.gettempdir())
    args = ap.parse_args()
    gl = glshim.abrir(W, H)
    print("GL:", gl.descripcion)
    glshim.instalar_shaderbang()
    gldecks.SALIDA = args.out
    dt.usar_gl(gl)
    current = {}
    texes = {}

    def fake_load(nombre, gl_=None, **kw):
        if nombre not in texes:
            texes[nombre] = Img(dt.subir_rgba(gl, np.ascontiguousarray(current["pic"][::-1]).tobytes(), W, H))
        return texes[nombre]
    dt.cargar_imagen = fake_load

    def shot(pic, **params):
        current["pic"] = pic
        base = dict(deckA="grid", deckB="texture", mix=1.0, blend="over", fit="cover")
        base.update(params)
        st = gldecks.nuevo_store(**base)
        banco = gldecks.Banco(gl, st)
        try:
            return banco.pintar(1.0)
        finally:
            banco.liberar()

    green = picture((0, 255, 0), (255, 0, 0))
    black = picture((0, 0, 0), (255, 255, 255))
    corner = lambda a: a[10:40, 10:40].reshape(-1, 3)
    square = lambda a: a[150:210, 270:370].reshape(-1, 3)

    texes.clear()
    a = shot(green, deckB="grid", mix=0.0)
    texes.clear()
    off = shot(green, key="off")
    report(corner(off).std(axis=0).max() < 3 and corner(off)[:, 1].mean() > 200, "key off: opaque, green stays")
    texes.clear()
    ck = shot(green, key="chroma")
    report(np.abs(corner(ck).astype(int) - corner(a).astype(int)).max() <= 3, "chroma: green screen shows deck A")
    report(square(ck)[:, 0].mean() > 200 and square(ck)[:, 1].mean() < 40, "chroma: the red subject stays")
    texes.clear()
    wrong = shot(green, key="chroma", key_hue=0.0)
    report(corner(wrong)[:, 1].mean() > 200, "chroma: a red key leaves the green alone")
    texes.clear()
    inv = shot(green, key="chroma", key_invert=True)
    report(corner(inv)[:, 1].mean() > 200 and np.abs(square(inv).astype(int) - square(a).astype(int)).max() <= 3,
           "invert: keeps the screen, keys the subject")
    texes.clear()
    lk = shot(black, key="luma", key_tol=0.2)
    report(np.abs(corner(lk).astype(int) - corner(a).astype(int)).max() <= 3, "luma: dark background transparent")
    report(square(lk).min() > 200, "luma: the bright subject stays")
    texes.clear()
    li = shot(black, key="luma", key_tol=0.2, key_invert=True)
    report(square(li).max() < 140 or np.abs(square(li).astype(int) - square(a).astype(int)).max() <= 3,
           "luma invert: the bright subject goes")
    texes.clear()
    mk = shot(green, key="chroma", blend="mask")
    report(corner(mk).max() <= 3 and square(mk).max() > 20, "mask: deck A only through the subject")
    half = green.copy()
    half[110:250, 220:420, 3] = 128                     # a 50 % translucent red subject on the green screen
    texes.clear()
    hk = shot(half, key="chroma")
    want = 0.5 * np.array([255, 0, 0]) + 0.5 * square(a).astype(float)
    report(np.abs(square(hk).astype(float) - want).max() <= 6, "chroma: the source's own alpha still counts")
    gldecks.guardar("key_checks.png", off, ck, inv, mk)
    print("images:", os.path.join(args.out, "key_checks.png"))
    print("result:", "all passed" if not failures else "%d failed" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
