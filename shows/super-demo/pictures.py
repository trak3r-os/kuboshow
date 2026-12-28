"""Draws the pictures of the Super Demo into pictures/: the huge words, the countdown, the scroller strip and a
stand-in for the live Amiga. Letters are rasterised from KuboShow's own font outlines (OFL fonts).

    python3 pictures.py
"""
import json
import os
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
OUT = HERE / "pictures"
FONTS = Path(__file__).resolve().parents[2] / "live/shaderdesk/assets/fonts"
SS = 3          # supersampling


def font(name):
    return json.loads((FONTS / ("glyphs_%s.json" % name)).read_text())


def width_of(f, text, cap, track=0.0):
    scale = cap / f["altura_mayuscula"]
    return sum(f["glifos"].get(c, f["glifos"][" "])["avance"] * scale + track * cap for c in text) - track * cap


def draw_text(mask, f, text, cap, x, y, track=0.0):
    """White letters on the L picture `mask`: left edge x, baseline y, capital height cap (pixels of `mask`)."""
    scale = cap / f["altura_mayuscula"]
    for c in text:
        g = f["glifos"].get(c, f["glifos"][" "])
        pts = [p for contour in g["contornos"] for p in contour]
        if pts:
            lo_x, hi_x = min(p[0] for p in pts), max(p[0] for p in pts)
            lo_y, hi_y = min(p[1] for p in pts), max(p[1] for p in pts)
            box = (int(x + lo_x * scale) - 2, int(y - hi_y * scale) - 2, int(x + hi_x * scale) + 3, int(y - lo_y * scale) + 3)
            glyph = Image.new("L", (box[2] - box[0], box[3] - box[1]), 0)
            for contour in g["contornos"]:           # even-odd fill: every contour flips what it covers
                one = Image.new("L", glyph.size, 0)
                ImageDraw.Draw(one).polygon([(x + px * scale - box[0], y - py * scale - box[1]) for px, py in contour], fill=255)
                glyph = ImageChops.difference(glyph, one)
            mask.paste(255, box[:2], glyph)
        x += g["avance"] * scale + track * cap
    return x


def word_mask(size, lines):
    """lines = [(font, text, cap, centre_x, baseline_y, max_width, track)] in picture pixels; supersampled mask."""
    mask = Image.new("L", (size[0] * SS, size[1] * SS), 0)
    boxes = []
    for name, text, cap, cx, base, maxw, track in lines:
        f = font(name)
        cap = min(cap, cap * maxw / width_of(f, text, cap, track))
        w = width_of(f, text, cap, track)
        draw_text(mask, f, text, cap * SS, (cx - w / 2) * SS, base * SS, track)
        boxes.append((base - cap, base))
    return mask, boxes


def grow(mask, px):
    """Dilated copy: `px` picture pixels wider all round."""
    small = mask.resize((mask.width // SS * 2, mask.height // SS * 2), Image.BILINEAR)
    for _ in range(int(px)):
        small = small.filter(ImageFilter.MaxFilter(5))          # 2 half pixels = 1 picture pixel a pass
    return small.resize(mask.size, Image.BICUBIC).point(lambda v: 255 if v > 128 else 0)


def ramp(size, stops):
    """A vertical gradient: stops = [(y in picture pixels, (r, g, b))]."""
    w, h = size
    column = Image.new("RGB", (1, h))
    for y in range(h):
        prev = stops[0]
        for stop in stops:
            if stop[0] >= y:
                break
            prev = stop
        a, b = prev, stop
        k = 0 if b[0] == a[0] else max(0, min(1, (y - a[0]) / (b[0] - a[0])))
        column.putpixel((0, y), tuple(round(a[1][i] + (b[1][i] - a[1][i]) * k) for i in range(3)))
    return column.resize((w, h), Image.NEAREST)


STYLES = {   # gradient down each line (0..1), inner rim, outer rim, halo
    "copper": ([(0, (255, 250, 210)), (.28, (255, 205, 80)), (.5, (255, 110, 20)), (.52, (110, 8, 40)), (.75, (230, 70, 20)), (1, (255, 232, 150))],
               (255, 244, 214), (22, 4, 34), (255, 120, 30)),
    "neon": ([(0, (255, 255, 255)), (.3, (255, 130, 220)), (.5, (235, 20, 165)), (.52, (45, 0, 90)), (.75, (40, 130, 255)), (1, (160, 255, 255))],
             (255, 255, 255), (16, 0, 44), (255, 30, 190)),
    "gold": ([(0, (255, 255, 235)), (.35, (255, 225, 60)), (.5, (240, 140, 0)), (.53, (120, 30, 0)), (.8, (255, 170, 0)), (1, (255, 250, 190))],
             (255, 255, 255), (60, 0, 20), (255, 90, 0)),
    "ice": ([(0, (255, 255, 255)), (.4, (140, 235, 255)), (.5, (20, 150, 230)), (.53, (5, 30, 90)), (.8, (40, 190, 220)), (1, (220, 255, 255))],
            (235, 255, 255), (2, 10, 40), (40, 200, 255)),
}


def styled(size, lines, style, rim=5, outer=8, halo=18, shadow=12):
    mask, boxes = word_mask(size, lines)
    grad, edge, line, glow = STYLES[style]
    big = mask.size
    fill = Image.new("RGB", big, grad[-1][1])
    top = 0
    for i, (y0, y1) in enumerate(boxes):
        bottom = size[1] if i == len(boxes) - 1 else (y1 + boxes[i + 1][0]) / 2
        band = ramp(big, [(int((y0 + t * (y1 - y0)) * SS), c) for t, c in grad])
        fill.paste(band.crop((0, int(top * SS), big[0], int(bottom * SS))), (0, int(top * SS)))
        top = bottom
    a, b = grow(mask, rim), grow(mask, rim + outer)
    face = Image.new("RGB", big, line)
    face.paste(edge, (0, 0), a)
    face.paste(fill, (0, 0), mask)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    solid = b.resize(size, Image.LANCZOS)
    if halo:
        soft = solid.filter(ImageFilter.GaussianBlur(halo)).point(lambda v: int(v * .8))
        layer = Image.new("RGBA", size, glow + (0,)); layer.putalpha(soft); out.alpha_composite(layer)
    if shadow:
        moved = ImageChops.offset(solid, shadow, shadow)
        layer = Image.new("RGBA", size, (0, 0, 10, 0)); layer.putalpha(moved.point(lambda v: int(v * .7))); out.alpha_composite(layer)
    front = face.resize(size, Image.LANCZOS).convert("RGBA"); front.putalpha(solid)
    out.alpha_composite(front)
    return out


def bigword():
    """For sd_bigword: red = face, green = thick rim around it, alpha = all of it."""
    mask, _ = word_mask((800, 600), [("bungee", "AMIGA", 250, 400, 268, 766, 0.0), ("bungee", "4000", 250, 400, 560, 766, 0.02)])
    rim = grow(mask, 10)
    face, all_ = mask.resize((800, 600), Image.LANCZOS), rim.resize((800, 600), Image.LANCZOS)
    return Image.merge("RGBA", (face, all_, Image.new("L", (800, 600), 0), all_))


def countdown():
    sheet = Image.new("RGBA", (1600, 1200), (0, 0, 0, 0))
    for i, digit in enumerate("4321"):
        mask, _ = word_mask((800, 600), [("bungee", digit, 380, 400, 490, 600, 0.0)])
        face = mask.resize((800, 600), Image.LANCZOS)
        rim = grow(mask, 14).resize((800, 600), Image.LANCZOS)
        sheet.paste(Image.merge("RGBA", (face, face, face, rim)), (i % 2 * 800, i // 2 * 600))
    return sheet


TUNNEL_TEXT = "KUBOSHOW  +  REAL AMIGA CODE  +  FRESH SHADERS  +  ONE TINY PI"
GREETINGS = "GREETINGS  +  AMIGA CODERS  +  PIXEL ARTISTS  +  TRACKERS  +  YOU!"


def strip():
    """Two texts of 4 rows each (1920 x 128 per row), 1920 x 1024: red = face, alpha = face and outline."""
    sheet = Image.new("RGBA", (1920, 1024), (0, 0, 0, 0))
    f = font("bungee")
    for n, text in enumerate((TUNNEL_TEXT, GREETINGS)):
        cap = min(88, 88 * 4350 / width_of(f, text, 88))
        mask = Image.new("L", (1920 * 4 * 2, 128 * 2), 0)
        draw_text(mask, f, text, cap * 2, 8, (64 + cap / 2) * 2)
        rim = mask
        for _ in range(7):
            rim = rim.filter(ImageFilter.MaxFilter(3))
        face, out = mask.resize((7680, 128), Image.LANCZOS), rim.resize((7680, 128), Image.LANCZOS)
        long = Image.merge("RGBA", (face, face, face, out))
        for row in range(4):
            sheet.paste(long.crop((row * 1920, 0, row * 1920 + 1920, 128)), (0, (n * 4 + row) * 128))
    return sheet


def still():
    """A capture-shaped frame (640 x 480, the Amiga picture where the capture card puts it) for when there is no Amiga."""
    import av
    frame = Image.new("RGB", (640, 480), (0, 0, 0))
    clip = HERE / "clips_sample" / "amiga_interferencia.mp4"
    if not clip.exists():
        clip = Path(os.environ.get("CLIPS_DIR", "~/kuboshow-clips")).expanduser() / "amiga_interferencia.mp4"
    if clip.exists():
        with av.open(str(clip)) as c:
            picture = next(p for i, p in enumerate(c.decode(video=0)) if i == 100).to_image()
    else:                                  # no clip at hand: rings of colour do the same job
        picture = Image.new("RGB", (640, 480))
        d = ImageDraw.Draw(picture)
        for r in range(400, 0, -20):
            d.ellipse((320 - r, 240 - r, 320 + r, 240 + r), ((r * 3) % 256, (r * 7) % 256, 220))
    frame.paste(picture.resize((410, 426)), (136, 33))
    return frame


def main():
    OUT.mkdir(exist_ok=True)
    W = (800, 600)
    pictures = {
        "sd_logo": styled(W, [("bungee", "KUBO", 215, 400, 278, 690, 0.0), ("bungee", "SHOW", 215, 400, 522, 710, 0.0)], "copper"),
        "sd_super": styled(W, [("bungee", "SUPER", 190, 400, 390, 728, 0.0)], "neon", 6, 10),
        "sd_demo": styled(W, [("bungee", "DEMO", 240, 400, 420, 720, 0.0)], "gold", 7, 11),
        "sd_breathe": styled(W, [("orbitron", "BREATHE", 66, 400, 540, 600, 0.34)], "ice", 2, 3, 14, 5),
        "sd_live": styled(W, [("bungee", "LIVE", 104, 400, 126, 520, 0.08), ("orbitron", "AMIGA 4000", 46, 400, 572, 560, 0.12)], "ice", 4, 7),
        "sd_mega": styled(W, [("bungee", "MEGA", 120, 400, 146, 600, 0.02), ("bungee", "DEMO", 120, 400, 570, 600, 0.02)], "gold", 6, 9),
        "sd_overdrive": styled(W, [("orbitron", "OVERDRIVE", 110, 400, 560, 752, 0.02)], "neon", 4, 8),
        "sd_big": bigword(),
        "sd_count": countdown(),
        "sd_strip": strip(),
        "sd_still": still(),
    }
    for name, picture in pictures.items():
        if name == "sd_still":
            picture.save(OUT / (name + ".png"))
        else:
            picture.save(OUT / (name + ".png"), optimize=True)
    print(len(pictures), "pictures in", OUT)


if __name__ == "__main__":
    main()
