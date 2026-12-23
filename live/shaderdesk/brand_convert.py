"""Converts one uploaded logo (SVG) or font (TTF/OTF) into what the desk loads.

brand_assets runs this as a separate process: a hostile or heavy file can only waste that process (it has a time
and memory limit) and the render loop keeps the interpreter to itself.

    python3 brand_convert.py logo|font INPUT OUTPUT.json

Only fonts need fontTools, imported on demand."""
import io
import json
import math
import os
import sys

import decks  # noqa: F401  (first: texto3d alone runs into the decks <-> decks_object import cycle)
import svg_outline
import texto3d

LOGO_DEPTH = .14                     # thickness, as a fraction of the longest side
GLYPH_POINTS = 220                   # as make_font: the render loop triangulates glyphs on first use
GLYPH_CONTOURS = 40
MAX_FONT_JSON = 2 * 1024 * 1024


class _Shape:
    """The logo as the only glyph of a texto3d font, to reuse its triangulation and extrusion."""

    unidades = altura_mayuscula = 1

    def __init__(self, contours):
        self.glifos = {"x": {"avance": 0}}
        self.triangles = texto3d.triangular(contours)

    def triangulacion(self, _char):
        return self.triangles


def convert_logo(data):
    logo = svg_outline.parse(data)
    contours = [[(x, logo["height"] - y) for x, y in c] for c in logo["contours"]]
    shape = _Shape(contours)
    points, triangles = shape.triangles
    wanted = abs(sum(svg_outline.area(c) for c in contours))
    filled = sum(abs(texto3d.area_con_signo([points[i] for i in t])) for t in triangles)
    if abs(filled - wanted) > .03 * wanted:
        raise svg_outline.SvgError("Part of this logo could not be filled: simplify the shapes in your editor.")
    mesh = texto3d.malla_texto("x", shape, profundidad=LOGO_DEPTH)
    lines = ["# KuboShow logo"]
    for tag, values, step in (("v", mesh.posiciones, 3), ("vn", mesh.normales, 3), ("vt", mesh.uvs, 2)):
        lines += [tag + "".join(" %.5f" % v for v in values[i:i + step]) for i in range(0, len(values), step)]
    lines += ["f" + "".join(" %d/%d/%d" % (i + 1, i + 1, i + 1) for i in mesh.indices[t:t + 3])
              for t in range(0, len(mesh.indices), 3)]
    logo["triangles"] = mesh.triangulos
    return {"obj": "\n".join(lines) + "\n", "meta": logo}


def _flattener(make_font):
    class Guarded(make_font.Aplanador):
        """make_font's pen with limits: composite glyphs can expand exponentially."""

        depth = parts = points = 0

        def addComponent(self, name, transformation):
            self.depth += 1
            self.parts += 1
            if self.depth > 6 or self.parts > 100:
                raise ValueError("a glyph is made of too many parts")
            super().addComponent(name, transformation)
            self.depth -= 1

        def _count(self):
            self.points += 1
            if self.points > 4000:
                raise ValueError("a glyph has too many points")

        def _lineTo(self, point):
            self._count()
            super()._lineTo(point)

        def _qCurveToOne(self, p1, p2):
            self._count()
            super()._qCurveToOne(p1, p2)

        def _curveToOne(self, p1, p2, p3):
            self._count()
            super()._curveToOne(p1, p2, p3)

    return Guarded


def _glyph(glyphs, name, pen_class, step, units):
    pen = pen_class(glyphs, step)
    glyphs[name].draw(pen)
    contours = [c for c in pen.contornos if len(c) > 2]
    if any(not (math.isfinite(v) and abs(v) <= 4 * units) for c in contours for p in c for v in p):
        raise ValueError("a glyph is far outside the letter box")
    advance = int(round(glyphs[name].width))
    if not 0 <= advance <= 4 * units:
        raise ValueError("a glyph has an impossible width")
    if contours:
        contours.sort(key=lambda c: -abs(svg_outline.area(c)))
        contours = svg_outline.simplify(contours[:GLYPH_CONTOURS], GLYPH_POINTS, floor=6)
        # overlapping parts (normal in variable fonts) would punch holes in the even-odd triangulator
        contours = svg_outline.unite([("nonzero", contours)])
    return {"avance": advance, "contornos": [[[round(x, 3), round(y, 3)] for x, y in c] for c in contours]}


def convert_font(data):
    try:
        import make_font
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.ttLib import TTFont
    except ImportError:
        raise ValueError("Font upload needs fontTools: pip install fonttools")
    font = TTFont(io.BytesIO(data), fontNumber=0)
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap() or {}
    units = int(font["head"].unitsPerEm)
    if not 16 <= units <= 16384:
        raise ValueError("The font has an invalid unit size.")
    missing = [c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if ord(c) not in cmap]
    if missing:
        raise ValueError("The font has no basic Latin letters (missing %s)." % " ".join(missing[:8]))
    bounds = BoundsPen(glyphs)
    glyphs[cmap[ord("H")]].draw(bounds)
    height = int(round(bounds.bounds[3])) if bounds.bounds else 0
    if not units * .2 <= height <= units * 2:
        raise ValueError("The capital letters of this font have an unusable height.")
    pen_class = _flattener(make_font)
    out, skipped, work = {}, 0, 0
    for char in make_font.CARACTERES:
        if ord(char) not in cmap:
            continue
        try:
            glyph = _glyph(glyphs, cmap[ord(char)], pen_class, height / 60, units)
        except Exception:
            skipped += 1
            continue
        work += sum(map(len, glyph["contornos"]))
        if (glyph["contornos"] or char.isspace()) and glyph["avance"] > 0:
            out[char] = glyph
    notes = []
    for upper in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if upper not in out:
            raise ValueError("The font has no drawable letter %s." % upper)
        if upper.lower() not in out:
            out[upper.lower()] = out[upper]
            notes.append("No lowercase letters: capitals are used instead.")
    out.setdefault(" ", {"avance": int(units * .3), "contornos": []})
    if any(digit not in out for digit in "0123456789"):
        notes.append("Some digits are missing: they show as spaces.")
    if skipped:
        notes.append("%d damaged or oversized characters were left out." % skipped)
    result = {"unidades": units, "altura_mayuscula": height, "glifos": out, "notes": sorted(set(notes))}
    if len(json.dumps(result, separators=(",", ":"))) > MAX_FONT_JSON:
        raise ValueError("The font is too detailed.")
    return result


def _limits(seconds):
    try:
        import resource
        os.nice(10)                                    # the show keeps priority
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 5))
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    except (ImportError, OSError, ValueError):
        pass


def main(argv):
    kind, source, target = argv
    _limits(120)
    try:
        with open(source, "rb") as stream:
            data = stream.read()
        reply = {"result": {"logo": convert_logo, "font": convert_font}[kind](data)}
    except (svg_outline.SvgError, ValueError) as error:
        reply = {"error": str(error)[:400]}
    except Exception:
        reply = {"error": "The file is damaged or not supported."}
    with open(target, "w", encoding="utf-8") as stream:
        json.dump(reply, stream, separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1:])
