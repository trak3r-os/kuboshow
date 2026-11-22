"""Rasterises the connection banner (a dark panel with text, bottom-left) as an RGBA buffer."""
import os

from PIL import Image, ImageDraw, ImageFont

_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
_MAX_PANEL = 0.9  # the panel never covers more than this share of the width
_QUIET = 3  # light border around the QR, in modules
_QR_TARGET = 0.25  # the QR aims at this share of the height
_MAX_QR = 0.45  # the QR is dropped rather than covering more than this share of the height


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


def render_banner(lines, width, height, qr=None):
    """RGBA bytes (width*height*4, rows top to bottom): transparent except a panel in the bottom-left.

    `qr` is an optional square bool matrix drawn at the right of the text, in whole-pixel modules."""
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
        step = int(size * 1.3)
        text_h = step * len(lines) - (step - size)
        module, gap = 0, 0
        if qr:
            module = max(round(height * _QR_TARGET) // (len(qr) + 2 * _QUIET), 2)
            if module * (len(qr) + 2 * _QUIET) > height * _MAX_QR:
                module = 0
            else:
                gap = pad
        qr_px = module * (len(qr) + 2 * _QUIET) if module else 0
        if widest + 2 * pad + gap + qr_px <= width * _MAX_PANEL or size <= 6:
            break
        size -= 1
    panel_w = int(widest) + 2 * pad + gap + qr_px
    panel_h = max(text_h, qr_px) + 2 * pad
    margin = max(height // 36, 2)
    x0, y0 = margin, max(height - panel_h - margin, 0)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([x0, y0, x0 + panel_w, y0 + panel_h], radius=max(size // 3, 1), fill=(0, 0, 0, 190))
    for number, line in enumerate(lines):
        draw.text((x0 + pad, y0 + pad + number * step), line, font=font, fill=(255, 255, 255, 255))
    if module:
        side = module * (len(qr) + 2 * _QUIET)
        qx, qy = x0 + panel_w - pad - side, y0 + pad
        draw.rectangle([qx, qy, qx + side - 1, qy + side - 1], fill=(255, 255, 255, 255))
        for row, cells in enumerate(qr):
            for col, dark in enumerate(cells):
                if dark:
                    px, py = qx + (col + _QUIET) * module, qy + (row + _QUIET) * module
                    draw.rectangle([px, py, px + module - 1, py + module - 1], fill=(0, 0, 0, 255))
    return image.tobytes()
