#!/usr/bin/env python3
"""Generates assets/fonts/glyphs.json (flattened contours of DejaVu Sans Bold) for 3D texto3d.Source.

Only this script needs fontTools; the Raspberry Pi reads the JSON without dependencies.

    python3 make_font.py                      # DejaVu Sans Bold -> assets/fonts/glyphs.json
    python3 make_font.py --ttf PATH --salida PATH

Format: {"units": int, "altura_mayuscula": int (yMax of 'H'),
          "glyphs": {"A": {"advance": int, "contours": [[[x, y], ...], ...]}, ...}}
Integer coordinates in font units (y up); each contour is a closed polygon without
repeating the first point. Curves are flattened with 2..6 steps depending on their length.
"""
import argparse
import json
import math
import os

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

TTF_POR_DEFECTO = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SALIDA_POR_DEFECTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts", "glyphs.json")
CARACTERES = ([chr(c) for c in range(0x20, 0x7F)] + [chr(c) for c in range(0xA0, 0x100)] + ["€"])
ESPACIOS = (" ", " ")
LIMITE_JSON = 400_000
LIMITE_PUNTOS = 220


class Aplanador(BasePen):
    """Pen that accumulates outlines as lists of (x, y), subdividing quadratics and cubics."""

    def __init__(self, glyph_set, longitud_paso):
        super().__init__(glyph_set)
        self.contornos, self._actual = [], []
        self.longitud_paso = longitud_paso

    def _pasos(self, *pts):
        largo = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        return max(2, min(6, int(largo / self.longitud_paso) + 1))

    def _moveTo(self, pt):
        self._actual = [pt]

    def _lineTo(self, pt):
        self._actual.append(pt)

    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        n = self._pasos(p0, p1, p2)
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self._actual.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                                 u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))

    def _curveToOne(self, p1, p2, p3):
        p0 = self._getCurrentPoint()
        n = self._pasos(p0, p1, p2, p3)
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self._actual.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                                 u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))

    def _closePath(self):
        if self._actual:
            self.contornos.append(self._actual)
        self._actual = []

    _endPath = _closePath


def limpiar(contorno):
    """Rounds to integers and removes duplicates (also the closure) and collinear points. [] if it becomes degenerate."""
    pts = []
    for x, y in contorno:
        p = (int(round(x)), int(round(y)))
        if not pts or p != pts[-1]:
            pts.append(p)
    while len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    cambio = True
    while cambio and len(pts) >= 3:
        cambio = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) == 0:
                del pts[i]
                cambio = True
                break
    return [list(p) for p in pts] if len(pts) >= 3 else []


def glifo(glyph_set, nombre, longitud_paso):
    pen = Aplanador(glyph_set, longitud_paso)
    glyph_set[nombre].draw(pen)
    contornos = [c for c in (limpiar(c) for c in pen.contornos) if c]
    return {"avance": int(glyph_set[nombre].width), "contornos": contornos}


def altura_mayuscula(glyph_set):
    """yMax of the 'H' glyph (measures the box with a boundary pen)."""
    from fontTools.pens.boundsPen import BoundsPen
    bp = BoundsPen(glyph_set)
    glyph_set["H"].draw(bp)
    if bp.bounds is None:
        raise ValueError("the glyph 'H' has no outlines")
    return int(round(bp.bounds[3]))


def generar(ttf, salida):
    font = TTFont(ttf)
    gs, cmap = font.getGlyphSet(), font.getBestCmap()
    unidades = int(font["head"].unitsPerEm)
    alt = altura_mayuscula(gs)
    glifos, reducidos = {}, []
    for c in CARACTERES:
        if ord(c) not in cmap:
            continue
        g = glifo(gs, cmap[ord(c)], alt / 60.0)
        if sum(len(k) for k in g["contornos"]) > LIMITE_PUNTOS:      # too many points: coarser curves
            g = glifo(gs, cmap[ord(c)], alt / 20.0)
            reducidos.append(c)
        if (g["contornos"] or c in ESPACIOS) and g["avance"] > 0:       # without progress (e.g. the soft script) doesn't work
            glifos[c] = g
    for c in ("A", "O", "ñ", "é", "€", " "):
        if c not in glifos:
            raise ValueError("missing essential glyph %r" % c)
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump({"unidades": unidades, "altura_mayuscula": alt, "glifos": glifos}, f,
                  separators=(",", ":"), ensure_ascii=False)
    with open(salida, encoding="utf-8") as f:
        datos = json.load(f)
    g = datos["glifos"]
    assert len(g["O"]["contornos"]) == 2, "the 'O' must have 2 outlines"
    for c, v in g.items():
        assert v["avance"] > 0, c
        assert c in ESPACIOS or all(len(k) >= 3 for k in v["contornos"]), c
    tam = os.path.getsize(salida)
    assert tam < LIMITE_JSON, "JSON too large: %d bytes" % tam
    peor = max(g, key=lambda c: sum(len(k) for k in g[c]["contornos"]))
    puntos = sum(len(k) for k in g[peor]["contornos"])
    print("glifos: %d | %d bytes | altura_mayuscula %d | unidades %d" % (len(g), tam, alt, unidades))
    print("glyph with most points: %r (%d) -> triangles ~ %d (face x2 + walls)" % (peor, puntos, puntos * 4))
    if reducidos:
        print("curvas toscas en:", "".join(reducidos))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ttf", default=TTF_POR_DEFECTO)
    ap.add_argument("--salida", default=SALIDA_POR_DEFECTO)
    a = ap.parse_args()
    generar(a.ttf, a.salida)
