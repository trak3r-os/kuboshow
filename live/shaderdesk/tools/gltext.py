#!/usr/bin/env python3
"""Numeric checks of the "text" deck (decks_text.py, extruded 3D text) with GLES REAL (Desk/EGL).

Usage (from live/shaderdesk):
    python3 tools/gltext.py [--salida DIR] [--solo a,b,c,d,e,f,g]

  a  "KuboShow" is visible (coverage > 0), centered, one drawing call, no GL error, and the font
     leaves FBO, VAO, viewport and depth as it found them.
  b  all characters of the font (ASCII, Latin-1, euro) are built and visible; a character that the
     font does not have is counted as a space; empty/space/only unknown text -> None and not drawn.
  c  depth: with the text rotated, more depth = more width on screen and another shading.
  d  auto-adjust: 24 "W" fit on screen; scale scales the size; short text is not reduced.
  e  pulse (scale hit and fall), auto-rotate, posX/posY move, materials change the color.
  f  hot text changes: no GL error, no growing buffers; release() frees everything.
  g  text over a shader (neon) with the complete Renderer at mix .5 (normal/add/screen) matches the
     mixing formula; deck B = text chosen by the Store.
Exits with code 0 if everything passes. Images are saved in --salida."""
import argparse
import math
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402

import globject as G                    # noqa: E402
import glshim                           # noqa: E402
from globject import (W, H, abrir, ancho_alto, caja, centro, cobertura, color_medio,  # noqa: E402
                      dif_media, guardar, informar, leer_textura, nuevo_store, BancoRenderer)

BASE = dict(text="KuboShow", depth=0.25, material="cian", rotX=0.0, rotY=0.0, rotZ=0.0, scale=1.0,
            posX=0.0, posY=0.0, spin=0.0, pulse=0.0, luz=35.0, hue=0.5, level=0.7, speed=1.0)


class BancoTexto:
    """The real "text" source with a Context like the one in decks.py."""

    def __init__(self, gl):
        import decks
        import decks_text
        self.gl, self.decks, self.mod = gl, decks, decks_text
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        self.fuente = decks_text.Texto3D()
        self.fuente.init(gl, W, H)
        self.ctx = decks.Contexto(gl, W, H)
        self.ctx.fbo, self.ctx.tex = decks.crear_fbo(gl, W, H)
        self.n = 0
        self.t = 0.0
        self._soltar()

    def _soltar(self):
        self.gl.glBindFramebuffer(self.gl.GL_FRAMEBUFFER, 0)
        self.gl.glBindVertexArray(0)

    def pintar(self, t=None, **params):
        """RGBA (H, W, 4) or None if the source does not return a texture."""
        gl, ctx = self.gl, self.ctx
        self.t = self.t if t is None else t
        p = dict(BASE)
        p.update(params)
        self.n += 1
        ctx.tiempo = ctx.ahora = self.t
        ctx.frame = ctx.n = self.n
        ctx.params = p
        ctx.hue, ctx.level, ctx.speed = p["hue"], p["level"], p["speed"]
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, ctx.fbo)
        gl.glViewport(0, 0, W, H)
        gl.glBindVertexArray(self.vao)
        gl.llamadas.clear()
        tex = self.fuente.render(ctx)
        self.elementos = gl.llamadas.count("elementos")
        self.restaurado = (gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING) == ctx.fbo
                           and gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING) == self.vao
                           and list(gl.glGetIntegerv(gl.GL_VIEWPORT)) == [0, 0, W, H]
                           and not gl.glIsEnabled(gl.GL_DEPTH_TEST) and not gl.glIsEnabled(gl.GL_BLEND))
        img = None
        if tex is not None:
            if not isinstance(tex, int):
                raise AssertionError("render must return a texture id or None, not %r" % (tex,))
            img = leer_textura(gl, tex)
        self._soltar()
        return img

    def liberar(self):
        self.fuente.release()
        self._soltar()


def ancho_de(img):
    c = caja(img)
    return ancho_alto(c)[0] if c else 0


# ---------------------------------------------------------------------------------------
def prueba_a(gl):
    print("\n[a] \"KuboShow\" is visible, centered, GL state intact")
    b = BancoTexto(gl)
    img = b.pintar()
    c = caja(img)
    informar(c is not None and cobertura(img) > 0.02, "cobertura %.1f%% (> 2%%)" % (100 * cobertura(img)))
    cx, cy = centro(c)
    informar(abs(cx - W / 2) < 12 and abs(cy - H / 2) < 12,
             "centered: box %s, center (%.1f, %.1f) versus (%d, %d)" % (c, cx, cy, W // 2, H // 2))
    w, h = ancho_alto(c)
    informar(2.0 < w / h < 9.0, "proportion of a one-line title: %dx%d px" % (w, h))
    informar(b.elementos == 1, "a single drawing call (glDrawElements=%d)" % b.elementos)
    informar(b.restaurado, "FBO, VAO, viewport, depth and blend as found")
    e = b.fuente.estado()
    informar(e["texto"] == "KuboShow" and e["triangulos"] > 500 and "error" not in e,
             "status(): %r, %d triangles, no error" % (e["texto"], e["triangulos"]))
    informar(img[..., 3][img[..., 3] > 0].min() >= 0 and (img[..., 3] == 255).any(),
             "there are opaque pixels and transparent background (alpha 0 outside: %s)" % bool((img[..., 3] == 0).any()))
    informar(gl.glGetError() == 0, "glGetError == 0")
    guardar("t_a_kuboshow.png", G.sobre_fondo(img))
    b.liberar()


def prueba_b(gl):
    print("\n[b] character repertoire, unknowns and empties")
    b = BancoTexto(gl)
    lotes = ["ABCDEFGHIJKLMNOPQRSTUVWX", "YZabcdefghijklmnopqrstuv", "wxyz0123456789!\"#$%&'()*+",
             ",-./:;<=>?@[\\]^_`{|}~", "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ", "×ØÙÚÛÜÝÞßàáâãäåæçèéêëìíîï",
             "ðñòóôõö÷øùúûüýþÿ€¡¢£¤¥¦§"]
    imgs = []
    for lote in lotes:
        img = b.pintar(text=lote, scale=1.0)
        ok = img is not None and cobertura(img) > 0.01 and gl.glGetError() == 0
        informar(ok, "%r is built and visible (coverage %.1f%%)" % (lote[:12] + "...", 100 * (cobertura(img) if img is not None else 0)))
        if img is not None:
            imgs.append(G.sobre_fondo(img))
    if imgs:
        G.mosaico("t_b_repertorio.png", imgs[:6], 2)
    sin = b.pintar(text="AB", scale=1.0)
    con = b.pintar(text="A日B", scale=1.0)
    informar(con is not None and ancho_de(con) > ancho_de(sin),
             "an unknown character counts as space: 'A日B' wider than 'AB' (%d > %d px)"
             % (ancho_de(con) if con is not None else 0, ancho_de(sin)))
    for texto in ("", "    ", "日本"):
        informar(b.pintar(text=texto) is None and b.elementos == 0,
                 "%r -> None and nothing drawn" % texto)
    informar(b.fuente.estado().get("error") is None, "the unknowns are not an error")
    informar(b.pintar(text="Ok") is not None, "it is recovered when text is rewritten")
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


def prueba_c(gl):
    print("\n[c] profundidad")
    b = BancoTexto(gl)
    fino = b.pintar(text="KUBO", rotY=60, depth=0.05)
    grueso = b.pintar(text="KUBO", rotY=60, depth=0.9)
    informar(ancho_de(grueso) > ancho_de(fino) + 6,
             "rotated 60 degrees, more depth = more width: %d px (0.05) -> %d px (0.9)"
             % (ancho_de(fino), ancho_de(grueso)))
    t_fino = b.fuente.estado()["triangulos"]
    informar(dif_media(fino, grueso) > 1.0, "other shading (avg. diff %.1f)" % dif_media(fino, grueso))
    informar(t_fino > 0, "%d triangulos" % t_fino)
    frontal_f = b.pintar(text="KUBO", rotY=0, depth=0.05)
    frontal_g = b.pintar(text="KUBO", rotY=0, depth=0.9)
    informar(ancho_de(frontal_g) >= ancho_de(frontal_f), "front-on, depth does not narrow the text")
    guardar("t_c_profundidad.png", G.sobre_fondo(fino), G.sobre_fondo(grueso))
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


def prueba_d(gl):
    print("\n[d] auto-adjust and scale")
    b = BancoTexto(gl)
    ancho = b.pintar(text="W" * 24, scale=1.0)
    c = caja(ancho)
    w = ancho_alto(c)[0]
    informar(c[0] >= 0 and c[2] <= W - 1 and 0.6 * W < w < 0.99 * W,
             "24 'W' fit on screen: %d px of %d (box x %d..%d)" % (w, W, c[0], c[2]))
    mitad = b.pintar(text="W" * 24, scale=0.5)
    r = ancho_de(mitad) / float(w)
    informar(0.4 < r < 0.6, "scale 0.5 halves the self-adjusting text (ratio %.2f)" % r)
    corto1 = b.pintar(text="Hi", scale=1.0)
    corto2 = b.pintar(text="Hi", scale=2.0)
    r = ancho_de(corto2) / float(ancho_de(corto1))
    informar(1.6 < r < 2.4, "short text: scale 2 -> %.2fx the width (no reduction)" % r)
    informar(ancho_de(corto1) < 0.5 * ancho_de(ancho), "short text does not expand to fill the screen")
    guardar("t_d_autoajuste.png", G.sobre_fondo(ancho), G.sobre_fondo(corto2))
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


def prueba_e(gl):
    print("\n[e] pulse, rotation, position and material")
    b = BancoTexto(gl)
    base = b.pintar(text="KUBO", t=0.0, pulse=0.0)
    golpe = b.pintar(text="KUBO", t=0.04, pulse=1.0)
    informar(ancho_de(golpe) > 1.12 * ancho_de(base),
             "pulse 1: immediate scale hit (%d -> %d px)" % (ancho_de(base), ancho_de(golpe)))
    for k in range(1, 9):
        caido = b.pintar(text="KUBO", t=0.04 + 0.25 * k, pulse=0.0)
    informar(abs(ancho_de(caido) - ancho_de(base)) <= 3, "y falls: %d px after 2 s" % ancho_de(caido))
    b.liberar()

    b = BancoTexto(gl)
    a0 = b.pintar(text="KUBO", t=0.0, spin=1.0)
    a1 = b.pintar(text="KUBO", t=2.0, spin=1.0)
    informar(dif_media(a0, a1) > 1.0, "spin 1: rotates with time (avg. diff %.1f)" % dif_media(a0, a1))
    # at scale 0.5 the text fits entirely also displaced (if it goes out, the cropped box falsifies the center)
    iz = b.pintar(text="KUBO", t=2.0, spin=0.0, scale=0.5, posX=-0.5)
    de = b.pintar(text="KUBO", t=2.0, spin=0.0, scale=0.5, posX=0.5)
    ci, cd = centro(caja(iz))[0], centro(caja(de))[0]
    informar(abs((cd - ci) - 320) < 8 and abs((ci + cd) / 2 - 320) < 10,
             "posX -0.5 / 0.5: centers %.0f and %.0f px (separated %.0f, expected 320; the side margins of "
             "the glyphs displace them by a few px)" % (ci, cd, cd - ci))
    ar = b.pintar(text="KUBO", t=2.0, spin=0.0, scale=0.5, posY=0.5)
    ab = b.pintar(text="KUBO", t=2.0, spin=0.0, scale=0.5, posY=-0.5)
    cya, cyb = centro(caja(ar))[1], centro(caja(ab))[1]
    informar(abs(cya - 90) < 6 and abs(cyb - 270) < 6,
             "posY +0.5 goes up and -0.5 goes down: centers %.0f and %.0f px (expected 90 and 270)" % (cya, cyb))
    c1 = color_medio(b.pintar(text="KUBO", spin=0.0, material="cian"))
    c2 = color_medio(b.pintar(text="KUBO", spin=0.0, material="cobre"))
    informar(np.abs(c1 - c2).max() > 20, "the materials change the color: cyan %s, copper %s"
             % (np.round(c1).astype(int), np.round(c2).astype(int)))
    informar(gl.glGetError() == 0, "glGetError == 0")
    guardar("t_e_posicion.png", G.sobre_fondo(iz), G.sobre_fondo(de))
    b.liberar()


def _contar_buffers(gl):
    """Number of live buffers if the shim counts them (glshim); None if it cannot be determined."""
    return getattr(gl, "buffers_vivos", None)


def prueba_f(gl):
    print("\n[f] live text changes and release")
    b = BancoTexto(gl)
    textos = ["Uno", "Dos tres", "Four", "", "Five!", "W" * 24, "iii", "Ñandú", "KuboShow"]
    ok = True
    for i, t in enumerate(textos * 3):
        img = b.pintar(text=t, t=i * 0.04)
        if t.strip() and img is None:
            ok = False
        if not t.strip() and img is not None:
            ok = False
        if gl.glGetError() != 0:
            ok = False
    informar(ok, "%d consecutive text changes without GL errors or inconsistent results" % (len(textos) * 3))
    t0 = time.perf_counter()
    for i in range(10):
        b.pintar(text="Text %d" % i, t=i * 0.04)
    informar(True, "informative: %.1f ms per text change + draw (Desk; NOT valid for the Pi)"
             % (100 * (time.perf_counter() - t0)))
    t0 = time.perf_counter()
    for i in range(30):
        b.pintar(text="KuboShow", t=i * 0.04)
    informar(True, "informative: %.1f ms per frame without change (Mesa)" % (1000 * (time.perf_counter() - t0) / 30))
    antes = _contar_buffers(gl)
    b.liberar()
    despues = _contar_buffers(gl)
    informar(b.fuente.escena is None, "release(): the scene is freed")
    if antes is not None and despues is not None:
        informar(despues <= antes - 1, "release(): free mesh buffers (%s -> %s)" % (antes, despues))
    informar(b.pintar(text="X") is None, "after release(), render() returns None and does not throw")
    informar(gl.glGetError() == 0, "glGetError == 0")


def prueba_g(gl):
    import decks
    print("\n[g] text over neon (full Renderer)")
    texto = dict(deckA="neon", deckB="text", text="KuboShow", material="cian", spin=0.0, scale=1.0)
    st = nuevo_store(mix=0.0, **texto)
    b = BancoRenderer(gl, st)
    a_solo = b.pintar(2.0)
    st.update({"mix": 1.0})
    t_solo = b.pintar(2.0)
    informar(b.elementos == 1 and b.dibujos == 1,
             "mix=1: B deck only: 1 glDrawElements + final pass (%d glDrawArrays)" % b.dibujos)
    en_texto = t_solo.sum(axis=2) > 30
    informar(0.02 < en_texto.mean() < 0.6, "text is seen at mix=1 (%.1f%% of the screen)" % (100 * en_texto.mean()))
    st.update({"mix": 0.0})
    informar(dif_media(b.pintar(2.0), a_solo) < 0.01 and b.elementos == 0,
             "mix=0: only neon, the text is not drawn (glDrawElements=%d)" % b.elementos)
    a, ob = a_solo / 255.0, t_solo / 255.0
    for blend in ("add", "screen", "normal"):
        st.update({"mix": 0.5, "blend": blend})
        real = b.pintar(2.0)
        esperado = np.clip(decks.componer_referencia(a, ob, 0.5, blend), 0.0, 1.0) * 255.0
        dmax = float(np.abs(real - esperado).max())
        visible = float(np.abs(real - a_solo)[en_texto].mean())
        informar(dmax <= 3 and visible > 8,
                 "%-6s mix .5: matches the formula (max diff %.1f) and the text is visible (avg diff %.1f over the neon)"
                 % (blend, dmax, visible))
        guardar("texto_sobre_neon_%s.png" % blend, a_solo, t_solo, real)
    st.update({"mix": 1.0, "text": "OTHER"})
    cambiado = b.pintar(2.0)
    informar(dif_media(cambiado, t_solo) > 1.0, "changing the text parameter to Store changes what is drawn")
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


PRUEBAS = {"a": prueba_a, "b": prueba_b, "c": prueba_c, "d": prueba_d, "e": prueba_e, "f": prueba_f,
           "g": prueba_g}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=tempfile.gettempdir(), help="directory of the PNGs")
    ap.add_argument("--solo", default=",".join(PRUEBAS), help="tests to run, e.g. a,c,g")
    args = ap.parse_args()
    G.SALIDA = args.salida
    os.makedirs(args.salida, exist_ok=True)
    gl = abrir()
    glshim.instalar_shaderbang()
    print("GL: " + gl.descripcion)
    for k in args.solo.split(","):
        PRUEBAS[k.strip()](gl)
    print("\n%s: %d failures" % ("ALL OK" if not G.fallos else "THERE ARE FAILURES", len(G.fallos)))
    for f in G.fallos:
        print("  - " + f)
    return 1 if G.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
