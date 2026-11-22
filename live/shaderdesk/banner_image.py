"""Rasterises the connection banner (a dark panel with text, bottom-left) as an RGBA buffer."""
import os

from PIL import Image, ImageDraw, ImageFont

_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
_MAX_PANEL = 0.9  # the panel never covers more than this share of the width


def _font(size):
    if os.path.exists(_FONT):
        try:
            return ImageFont.truetype(_FONT, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except (TypeError, OSError):
        return ImageFont.load_default()


def render_banner(lines, width, height):
    """RGBA bytes (width*height*4, rows top to bottom): transparent except a panel in the bottom-left."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    lines = [str(line) for line in (lines or []) if str(line).strip()]
    if not lines:
        return bytes(width * height * 4)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    size = max(height // 22, 6)
    while True:
        font = _font(size)
        widest = max(probe.textlength(line, font=font) for line in lines)
        pad = max(size // 2, 3)
        if widest + 2 * pad <= width * _MAX_PANEL or size <= 6:
            break
        size -= 1
    step = int(size * 1.3)
    panel_w, panel_h = int(widest) + 2 * pad, step * len(lines) + 2 * pad - (step - size)
    margin = max(height // 36, 2)
    x0, y0 = margin, max(height - panel_h - margin, 0)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([x0, y0, x0 + panel_w, y0 + panel_h], radius=max(size // 3, 1), fill=(0, 0, 0, 190))
    for number, line in enumerate(lines):
        draw.text((x0 + pad, y0 + pad + number * step), line, font=font, fill=(255, 255, 255, 255))
    return image.tobytes()
