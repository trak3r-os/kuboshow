"""Draws the text and the logo of the overlay into RGBA pictures with Pillow, once per change.

The letters come from the glyph outlines the desk ships (assets/fonts, the ones of the 3D text), so they look the
same on every machine and have accents and the n with tilde. Nothing here runs per frame."""
import math
from functools import lru_cache
from typing import NamedTuple

import catalog
import decks_text
from overlay import LOOKS

SUPERSAMPLE = 4                     # glyph edges are drawn this many times bigger and averaged down
TILE = 2048                         # a long ticker is cut into textures no wider than this
MAX_STRIP = 16384                   # and a longer one is drawn smaller and stretched
_ASCENT, _DESCENT, _LINE = 1.32, 0.40, 1.55      # of a capital's height: room for accents and tails

# Per look: typeface, outline and shadow (x, y, blur, opacity) as parts of a capital's height.
_STYLES = {
    "bold": {"font": "sans", "outline": .085, "shadow": (.03, .10, .14, .80)},
    "bar": {"font": "sans", "box": .70},
    "poster": {"font": "bungee", "outline": .14, "shadow": (.12, .12, 0.0, 1.0)},
    "elegant": {"font": "serif", "outline": .04, "shadow": (0.0, .05, .24, .95)},
    "neon": {"font": "audio", "outline": .05, "rim": .13, "shadow": (0.0, 0.0, .34, .90), "glow": .24},
    "pixel": {"font": "pixel", "outline": .13, "shadow": (.16, .16, 0.0, .85)},
}
assert set(_STYLES) == set(LOOKS)


class Tile(NamedTuple):
    data: bytes                     # RGBA, bottom row first
    width: int
    height: int
    left: float                     # of the texture, from the left of the visible block, in raster pixels
    top: float
    lo: float                       # part of the texture this tile draws, 0..1 across
    hi: float


class Raster(NamedTuple):
    tiles: tuple
    width: float                    # of the visible block, in pixels of the picture
    height: float
    scale: float                    # pixels of the picture per raster pixel
    band: float                     # opacity of the dark (or light) band behind a ticker, 0 for none
    band_rgb: tuple


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def edge_colour(rgb):
    """What goes around letters of this colour so that they read over any picture."""
    dark = (.299 * rgb[0] + .587 * rgb[1] + .114 * rgb[2]) < 90
    return (255, 255, 255) if dark else (8, 10, 16)


@lru_cache(maxsize=1024)
def _glyph(font, char, cap, stroke):
    """(fill mask, outline mask or None, offset x, offset y, advance) of one character at `cap` pixels per capital.
    The offset is from the pen position on the base line to the top left of the masks."""
    from PIL import Image, ImageDraw

    source = decks_text.cargar_fuente(font)
    glyph = source.glifos.get(char) or source.glifos.get(" ")
    scale = cap / source.altura_mayuscula
    advance = (glyph["avance"] if glyph else source.altura_mayuscula / 2) * scale
    contours = [c for c in glyph["contornos"] if len(c) > 2] if glyph else []
    if not contours:
        return None, None, 0, 0, advance
    reach = math.ceil(stroke) + 2
    xs = [x * scale for c in contours for x, _ in c]
    ys = [-y * scale for c in contours for _, y in c]
    x0, y0 = math.floor(min(xs)) - reach, math.floor(min(ys)) - reach
    size = math.ceil(max(xs)) + reach - x0, math.ceil(max(ys)) + reach - y0
    big = size[0] * SUPERSAMPLE, size[1] * SUPERSAMPLE
    shapes = [[((x * scale - x0) * SUPERSAMPLE, (-y * scale - y0) * SUPERSAMPLE) for x, y in c] for c in contours]

    def area(points):
        return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))

    shapes.sort(key=lambda s: -abs(area(s)))        # outer shapes first, then what is inside them
    solid = area(shapes[0]) > 0                     # the way round of an outer contour in this font
    fill = Image.new("L", big, 0)
    draw = ImageDraw.Draw(fill)
    for shape in shapes:
        draw.polygon(shape, fill=255 if (area(shape) > 0) == solid else 0)
    outline = None
    if stroke > 0:
        wide = fill.copy()
        draw = ImageDraw.Draw(wide)
        radius = stroke * SUPERSAMPLE
        for shape in shapes:
            draw.line(shape + shape[:2], fill=255, width=max(1, round(2 * radius)), joint="curve")
        outline = wide.resize(size, Image.Resampling.BOX)
    return fill.resize(size, Image.Resampling.BOX), outline, x0, y0, advance


def _width(font, line, cap, spacing=0.0):
    return sum(_glyph(font, ch, cap, spacing)[4] for ch in line)


def layout(font, text, cap, stroke, max_width, max_height):
    """(lines, cap): the words wrapped to `max_width`, in smaller letters if they still do not fit."""
    paragraphs = [" ".join(p.split()) for p in text.strip("\n").split("\n")]
    widest = max(_width(font, p, cap, stroke(cap)) for p in paragraphs)
    if max_width < widest <= max_width * 1.18:      # a little too long: smaller reads better than one word alone
        cap = max(8, int(cap * max_width / widest))
    while True:
        lines, fits = [], True
        for paragraph in paragraphs:
            line = ""
            for word in paragraph.split():
                longer = line + " " + word if line else word
                if line and _width(font, longer, cap, stroke(cap)) > max_width:
                    lines.append(line)
                    line = word
                else:
                    line = longer
            lines.append(line)
            fits &= all(_width(font, one, cap, stroke(cap)) <= max_width for one in lines)
        height = (_ASCENT + _DESCENT + _LINE * (len(lines) - 1)) * cap
        if (fits and height <= max_height) or cap <= 8:
            return lines, cap
        cap = max(8, int(cap * .92))


def _letters(font, lines, cap, stroke, pad, width, height, spacing=None):
    """Fill and outline masks of the whole block, centred line by line. `spacing`: the outline the lines are placed
    by, when another width of outline is drawn over the same letters."""
    from PIL import Image

    size = width + 2 * pad, height + 2 * pad
    fill, outline = Image.new("L", size, 0), Image.new("L", size, 0)
    for number, line in enumerate(lines):
        pen = pad + (width - _width(font, line, cap, stroke if spacing is None else spacing)) / 2
        base = pad + round((_ASCENT + _LINE * number) * cap)
        for char in line:
            mask, wide, x, y, advance = _glyph(font, char, cap, stroke)
            if mask is not None:
                at = round(pen) + x, base + y
                fill.paste(255, at, mask)
                outline.paste(255, at, wide if wide is not None else mask)
            pen += advance
    return fill, outline


def _layer(picture, mask, rgb, opacity=1.0):
    from PIL import Image

    layer = Image.new("RGBA", picture.size, rgb + (0,))
    layer.putalpha(mask if opacity >= 1 else mask.point(lambda v: round(v * opacity)))
    picture.alpha_composite(layer)


def _shifted(mask, dx, dy, blur):
    from PIL import Image, ImageFilter

    moved = Image.new("L", mask.size, 0)
    moved.paste(mask, (dx, dy))
    return moved.filter(ImageFilter.GaussianBlur(blur)) if blur >= .5 else moved


def _tiles(picture, pad):
    """The picture cut into textures of at most TILE across, with two pixels of their neighbours."""
    from PIL import Image

    total, high = picture.size
    step = TILE - 4
    cuts = [0] if total <= TILE else list(range(0, total, step))
    tiles = []
    for n, start in enumerate(cuts):
        end = total if len(cuts) == 1 else min(total, start + step)
        left, right = max(0, start - 2), min(total, end + 2)
        part = picture.crop((left, 0, right, high)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        wide = right - left
        tiles.append(Tile(part.tobytes(), wide, high, left - pad, -pad,
                          -1.0 if n == 0 else (start - left) / wide,
                          2.0 if n == len(cuts) - 1 else (end - left) / wide))
    return tuple(tiles)


def raster_text(spec, width, height):
    """The Raster of a text slot on a picture of `width` x `height` pixels, or None if there is nothing to draw."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    text, style = spec["text"].strip(), _STYLES[spec["look"]]
    if not text:
        return None
    font, scroll = style["font"], spec["scroll"]
    cap = max(8, round(spec["size"] * height))
    stroke = lambda c: round(style.get("outline", 0) * c, 1)
    if scroll:
        lines = ["      ".join(" ".join(p.split()) for p in text.split("\n") if p.strip())]
        scale = 1.0
        long = _width(font, lines[0], cap, stroke(cap))
        if long > MAX_STRIP - 4 * cap:              # drawn smaller, stretched back on the wall
            small = max(8, int(cap * (MAX_STRIP - 4 * cap) / long))
            scale, cap = cap / small, small
    else:
        boxed = "box" in style
        lines, cap = layout(font, text, cap, stroke, width * (.90 if boxed else .94), height * .92)
        scale = 1.0
    s = stroke(cap)
    dx, dy, blur, opacity = style.get("shadow", (0, 0, 0, 0))
    dx, dy, blur = round(dx * cap), round(dy * cap), blur * cap
    glow = style.get("glow", 0) * cap
    pad = math.ceil(max(max(s, style.get("rim", 0) * cap) + max(abs(dx), abs(dy)) + 2 * blur, 2.5 * glow)) + 2
    wide = math.ceil(max(_width(font, line, cap, s) for line in lines) + 2 * s)
    high = math.ceil((_ASCENT + _DESCENT + _LINE * (len(lines) - 1)) * cap)
    colour = _rgb(spec["color"])
    edge = edge_colour(colour)
    band, inner = 0.0, 0
    if "box" in style:
        inner = round(.5 * cap)                     # room between the letters and the side of the bar
        wide += 2 * inner
    fill, outline = _letters(font, lines, cap, s, pad, wide, high)
    picture = Image.new("RGBA", fill.size, edge + (0,))
    if "box" in style:
        if scroll:
            band = style["box"]
        else:
            box = Image.new("L", fill.size, 0)
            ImageDraw.Draw(box).rounded_rectangle((pad, pad, pad + wide - 1, pad + high - 1),
                                                  radius=round(.28 * cap), fill=255)
            _layer(picture, box, edge, style["box"])
    if opacity:
        shadow = _shifted(outline, dx, dy, blur)
        _layer(picture, shadow, edge, opacity)
    if glow:
        halo = outline.filter(ImageFilter.GaussianBlur(glow)).point(lambda v: min(255, round(v * 2.2)))
        _layer(picture, halo, colour)
        _layer(picture, _letters(font, lines, cap, round(style["rim"] * cap, 1), pad, wide, high, s)[1], edge, .85)
    if s:
        if "glow" in style:                          # a neon tube: the colour around an almost white core
            _layer(picture, outline, colour)
        else:
            _layer(picture, ImageChops.lighter(outline, fill), edge)
    core = tuple(round(c + (255 - c) * .75) for c in colour) if "glow" in style else colour
    _layer(picture, fill, core)
    return Raster(_tiles(picture, pad), wide * scale, high * scale, scale, band, edge)


def raster_logo(spec, width, height):
    """The Raster of the logo slot, or None if there is no such picture on this desk."""
    from PIL import Image

    path = catalog.ruta_asset("imagenes", spec["image"]) if spec["image"] else None
    if path is None:
        return None
    with Image.open(path) as source:
        picture = source.convert("RGBA")
    aspect = picture.width / picture.height
    high = spec["size"] * height
    wide = high * aspect
    if wide > width * .9:
        wide, high = width * .9, width * .9 / aspect
    wide, high = max(1, round(wide)), max(1, round(high))
    picture = picture.resize((wide, high), Image.Resampling.LANCZOS)
    blur = max(1.0, min(wide, high) * .035)
    pad = math.ceil(3 * blur) + 2
    mark = Image.new("RGBA", (wide + 2 * pad, high + 2 * pad), (0, 0, 0, 0))
    mark.paste(picture, (pad, pad))
    out = Image.new("RGBA", mark.size, (0, 0, 0, 0))
    _layer(out, _shifted(mark.getchannel("A"), 0, round(blur * .6), blur), (0, 0, 0), .5)     # a soft shadow
    out.alpha_composite(mark)
    return Raster(_tiles(out, pad), wide, high, 1.0, 0.0, (0, 0, 0))


def raster(slot, spec, width, height):
    return (raster_text if slot == "text" else raster_logo)(spec, width, height)
