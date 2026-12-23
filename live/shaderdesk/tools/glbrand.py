#!/usr/bin/env python3
"""Checks uploaded logos and fonts (brand_assets) with real GLES (Mesa/EGL).

Usage (from live/shaderdesk):
    python3 tools/glbrand.py [--salida DIR] [--font FILE.ttf]

A logo with a hole (a ring) is uploaded to a temporary directory: the object deck shows the hole, and as a mask
over the Neon shader only the ring lets it through. A system font is uploaded and draws the 3D text.
Exits with code 0 if everything passes."""
import argparse
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(AQUI), AQUI]

import numpy as np                      # noqa: E402

import globject as G                    # noqa: E402
import glshim                           # noqa: E402
from globject import H, W, BancoRenderer, abrir, dif_media, guardar, informar, nuevo_store  # noqa: E402
from gltext import BancoTexto           # noqa: E402

RING = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        b'<path fill-rule="evenodd" d="M50 2a48 48 0 1 1-.01 0zM50 22a28 28 0 1 1-.01 0z"/></svg>')
FRONT = dict(rotX=0.0, rotY=0.0, rotZ=0.0, spin=0.0, pulse=0.0, posX=0.0, posY=0.0)


def disc(inner, outer):
    """Pixels between two radii (fractions of the screen height) around the centre."""
    y, x = np.mgrid[0:H, 0:W]
    r = np.hypot(x - (W - 1) / 2, y - (H - 1) / 2) / H
    return (r >= inner) & (r < outer)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=tempfile.gettempdir())
    ap.add_argument("--font", default="/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf")
    args = ap.parse_args()
    G.SALIDA = args.salida
    os.makedirs(args.salida, exist_ok=True)
    import brand_assets
    data = tempfile.TemporaryDirectory()
    brand_assets.set_dir(data.name)
    gl = abrir()
    glshim.instalar_shaderbang()
    print("GL: " + gl.descripcion)

    print("\n[logo] a ring shows its hole")
    logo = brand_assets.upload("logos", "ring.svg", RING)["id"]
    bank = G.Banco(gl)
    img = bank.pintar(model=logo, scale=1.3, **FRONT)
    alpha = img[..., 3]
    # the ring is normalised to a unit sphere: outer radius ~1 world unit, the screen is 2.91 units high
    hole, ring = disc(0, .2), disc(.30, .40)
    informar((alpha[hole] < 8).mean() > .99, "hole: %.1f%% of its pixels are empty" % (100 * (alpha[hole] < 8).mean()))
    informar((alpha[ring] > 247).mean() > .99, "ring: %.1f%% of its pixels are solid" % (100 * (alpha[ring] > 247).mean()))
    informar("error" not in bank.fuente.estado() and gl.glGetError() == 0, "no error: %r" % bank.fuente.estado())
    guardar("brand_logo.png", G.sobre_fondo(img))
    bank.liberar()

    print("\n[mask] the logo cuts deck A")
    store = nuevo_store(deckA="neon", deckB="object", model=logo, blend="mask", mix=0.0, scale=1.3,
                        material="cromo", **FRONT)
    renderer = BancoRenderer(gl, store)
    plain = renderer.pintar(2.0)
    store.update({"mix": 1.0})
    masked = renderer.pintar(2.0)
    informar(plain[hole].max() > 20, "deck A alone has a picture where the hole will be")
    informar(masked[hole].max() <= 3, "masked: the hole is black (max %d)" % masked[hole].max())
    informar(dif_media(masked[ring], plain[ring]) < 2, "masked: the ring shows deck A untouched (diff %.2f)"
             % dif_media(masked[ring], plain[ring]))
    informar(masked[disc(.55, 2)].max() <= 3, "masked: black outside the logo")
    guardar("brand_mask.png", plain, masked)
    renderer.liberar()

    print("\n[font] an uploaded font draws the 3D text")
    if not os.path.isfile(args.font) or not brand_assets.has_fonttools():
        print("  skipped: needs %s and fontTools" % args.font)
    else:
        with open(args.font, "rb") as stream:
            font = brand_assets.upload("fonts", "check.ttf", stream.read())["id"]
        text = BancoTexto(gl)
        base = text.pintar(text="Abg 09")
        own = text.pintar(text="Abg 09", font=font)
        state = text.fuente.estado()
        informar(own is not None and (own[..., 3] > 16).mean() > .02 and "error" not in state, "drawn: %r" % state)
        informar(dif_media(base, own) > 2, "it differs from DejaVu Sans (diff %.1f)" % dif_media(base, own))
        brand_assets.delete(font)
        gone = text.pintar(text="Abg 09", font=font)
        informar(dif_media(gone, base) < .01 and font in text.fuente.estado().get("error", ""),
                 "deleted while on screen: default typeface and a visible error")
        informar(gl.glGetError() == 0, "glGetError == 0")
        guardar("brand_font.png", G.sobre_fondo(base), G.sobre_fondo(own))
        text.liberar()

    data.cleanup()
    print("\n%s: %d failures" % ("ALL OK" if not G.fallos else "THERE ARE FAILURES", len(G.fallos)))
    return 1 if G.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
