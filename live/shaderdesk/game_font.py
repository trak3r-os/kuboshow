"""The letters of the wall games: one small atlas (red = the letter, green = its halo), made once with Pillow."""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
CHARS = "".join(chr(c) for c in range(33, 127))
CELL_W, CELL_H, COLUMNS = 80, 96, 12
_SIZE, _PAD = 58, 16
SIZE = (CELL_W * COLUMNS, CELL_H * ((len(CHARS) + COLUMNS - 1) // COLUMNS))
_built = None


def _font():
    if os.path.exists(_FONT):
        return ImageFont.truetype(_FONT, _SIZE)
    return ImageFont.load_default(size=_SIZE)


def atlas():
    """(RGB bytes top row first, {char: (advance, width, u0, v0, u1, v1)}, cap height); lengths in font pixels."""
    global _built
    if _built is None:
        font = _font()
        fill = Image.new("L", SIZE, 0)
        draw = ImageDraw.Draw(fill)
        metrics = {}
        for index, char in enumerate(CHARS):
            x, y = (index % COLUMNS) * CELL_W, (index // COLUMNS) * CELL_H
            draw.text((x + _PAD, y + _PAD), char, font=font, fill=255)
            advance = font.getlength(char)
            width = min(CELL_W, advance + 2 * _PAD)
            metrics[char] = (advance, width, x / SIZE[0], y / SIZE[1], (x + width) / SIZE[0], (y + CELL_H) / SIZE[1])
        near = fill.filter(ImageFilter.GaussianBlur(3))
        far = fill.filter(ImageFilter.GaussianBlur(8))
        halo = ImageChops.add(near.point(lambda v: min(255, int(v * 1.2))), far.point(lambda v: min(255, int(v * 1.6))))
        data = Image.merge("RGB", (fill, halo, Image.new("L", SIZE, 0))).tobytes()
        top, bottom = font.getbbox("H")[1], font.getbbox("H")[3]
        _built = (data, metrics, (bottom - top, top + _PAD))
    return _built


def width(text, height):
    """How long a line is whose capitals are `height` tall."""
    _, metrics, (cap, _) = atlas()
    return sum(metrics[c][0] if c in metrics else _SIZE * .35 for c in text) * height / cap


def layout(text, x, y, height, align="center"):
    """Quads [(x0, y0, x1, y1, u0, v0, u1, v1)] of a line whose capitals are `height` tall, centred on y."""
    _, metrics, (cap, cap_top) = atlas()
    scale = height / cap
    long = width(text, height)
    pen = x - (long / 2 if align == "center" else long if align == "right" else 0)
    top = y - height / 2 - cap_top * scale
    quads = []
    for char in text:
        if char == " " or char not in metrics:
            pen += _SIZE * .35 * scale
            continue
        advance, cell, u0, v0, u1, v1 = metrics[char]
        quads.append((pen - _PAD * scale, top, pen + (cell - _PAD) * scale, top + CELL_H * scale, u0, v0, u1, v1))
        pen += advance * scale
    return quads
