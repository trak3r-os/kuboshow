"""Draws the title pictures of Amiga Arcade into pictures/: letters rasterised from KuboShow's own font outlines.

    python3 pictures.py [key ...]

aa_t_<key>.png (1024 x 1024, one per program):   0-640  the opening card
                                               640-760  LOADING
                                               760-888  the lit sign (title in one line)
                                               888-1016 the moving label: one text 2048 long in two rows of 64
aa_coin.png, aa_greets1..3.png, aa_precalc.png: the opening and end of the show, the wait of Concrete.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from programs import PROGRAMS

HERE = Path(__file__).resolve().parent
OUT = HERE / "pictures"
FONTS = Path(__file__).resolve().parents[2] / "live/shaderdesk/assets/fonts"
SS = 2          # supersampling

_fonts = {}


def font(name):
    if name not in _fonts:
        _fonts[name] = json.loads((FONTS / ("glyphs_%s.json" % name)).read_text())
    return _fonts[name]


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


def grow(mask, px):
    """Dilated copy, `px` picture pixels wider all round."""
    n, small = int(px) * SS, mask
    while n > 0:
        step = min(n, 4)
        small = small.filter(ImageFilter.MaxFilter(2 * step + 1))
        n -= step
    return small


def ramp(w, h, y0, y1, stops):
    """A vertical gradient picture w x h: stops = [(0..1 between y0 and y1, colour)]."""
    column = Image.new("RGB", (1, h))
    for y in range(h):
        t = max(0.0, min(1.0, (y - y0) / max(1, y1 - y0)))
        prev = stops[0]
        for stop in stops:
            if stop[0] >= t:
                break
            prev = stop
        k = 0 if stop[0] == prev[0] else max(0.0, min(1.0, (t - prev[0]) / (stop[0] - prev[0])))
        column.putpixel((0, y), tuple(round(prev[1][i] + (stop[1][i] - prev[1][i]) * k) for i in range(3)))
    return column.resize((w, h), Image.NEAREST)


STYLES = {   # gradient down each line, inner rim, outer rim, halo
    "copper": ([(0, (255, 250, 210)), (.28, (255, 205, 80)), (.5, (255, 110, 20)), (.52, (110, 8, 40)), (.75, (230, 70, 20)), (1, (255, 232, 150))],
               (255, 244, 214), (22, 4, 34), (255, 120, 30)),
    "neon": ([(0, (255, 255, 255)), (.3, (255, 130, 220)), (.5, (235, 20, 165)), (.52, (45, 0, 90)), (.75, (40, 130, 255)), (1, (160, 255, 255))],
             (255, 255, 255), (16, 0, 44), (255, 30, 190)),
    "gold": ([(0, (255, 255, 235)), (.35, (255, 225, 60)), (.5, (240, 140, 0)), (.53, (120, 30, 0)), (.8, (255, 170, 0)), (1, (255, 250, 190))],
             (255, 255, 255), (60, 0, 20), (255, 90, 0)),
    "ice": ([(0, (255, 255, 255)), (.4, (140, 235, 255)), (.5, (20, 150, 230)), (.53, (5, 30, 90)), (.8, (40, 190, 220)), (1, (220, 255, 255))],
            (235, 255, 255), (2, 10, 40), (40, 200, 255)),
}


def line(sheet, text, style, cap, cx, base, maxw, name="bungee", track=0.0, rim=None, outer=None, halo=None, shadow=None):
    """One line of styled letters composited on the RGBA `sheet`: centred on cx, standing on base."""
    f = font(name)
    cap = min(cap, cap * maxw / width_of(f, text, cap, track))
    w = width_of(f, text, cap, track)
    rim = max(1, round(cap / 38)) if rim is None else rim
    outer = max(2, round(cap / 20)) if outer is None else outer
    halo = round(cap / 9) if halo is None else halo
    shadow = round(cap / 14) if shadow is None else shadow
    pad = rim + outer + halo * 2 + shadow + 6
    size = (int(w) + 2 * pad, int(cap * 1.5) + 2 * pad)
    bx, by = pad, pad + int(cap * 1.1)
    mask = Image.new("L", (size[0] * SS, size[1] * SS), 0)
    draw_text(mask, f, text, cap * SS, bx * SS, by * SS, track)
    grad, edge, dark, glow = STYLES[style]
    a, b = grow(mask, rim), grow(mask, rim + outer)
    face = Image.new("RGB", mask.size, dark)
    face.paste(edge, (0, 0), a)
    face.paste(ramp(mask.width, mask.height, (by - cap) * SS, by * SS, grad), (0, 0), mask)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    solid = b.resize(size, Image.LANCZOS)
    if halo:
        soft = solid.filter(ImageFilter.GaussianBlur(halo)).point(lambda v: int(v * .7))
        lay = Image.new("RGBA", size, glow + (0,))
        lay.putalpha(soft)
        out.alpha_composite(lay)
    if shadow:
        lay = Image.new("RGBA", size, (0, 0, 10, 0))
        lay.putalpha(ImageChops.offset(solid, shadow, shadow).point(lambda v: int(v * .75)))
        out.alpha_composite(lay)
    front = face.resize(size, Image.LANCZOS).convert("RGBA")
    front.putalpha(solid)
    out.alpha_composite(front)
    x, y = int(round(cx - w / 2 - bx)), int(round(base - by))
    # alpha_composite wants a destination inside the sheet
    sx, sy = max(0, -x), max(0, -y)
    part = out.crop((sx, sy, min(size[0], sheet.width - x), min(size[1], sheet.height - y)))
    sheet.alpha_composite(part, (x + sx, y + sy))


def region(sheet, box, draw):
    """Draws on a picture of its own, so that no halo crosses into the next region."""
    part = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0))
    draw(part)
    sheet.paste(part, box[:2])


def label(text):
    """One text repeated to fill exactly 2048 x 64 (red = face, alpha = face and outline), cut into two rows."""
    f = font("bungee")
    unit = text + "  +  "
    cap = 34
    times = max(1, round(2048 / width_of(f, unit, cap)))
    w = int(width_of(f, unit, cap)) + 4
    mask = Image.new("L", (w * SS, 64 * SS), 0)
    draw_text(mask, f, unit, cap * SS, 0, 49 * SS)
    one = mask.crop((0, 0, int((width_of(f, unit, cap)) * SS), 64 * SS))
    long = Image.new("L", (one.width * times, 64 * SS), 0)
    for i in range(times):
        long.paste(one, (i * one.width, 0))
    long = long.resize((2048 * SS, 64 * SS), Image.LANCZOS)
    rim = grow(long, 3)
    face, all_ = long.resize((2048, 64), Image.LANCZOS), rim.resize((2048, 64), Image.LANCZOS)
    strip = Image.merge("RGBA", (face, face, face, all_))
    out = Image.new("RGBA", (1024, 128), (0, 0, 0, 0))
    out.paste(strip.crop((0, 0, 1024, 64)), (0, 0))
    out.paste(strip.crop((1024, 0, 2048, 64)), (0, 64))
    return out


def card(p):
    sheet = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))

    def opening(s):
        line(s, p["top"], "ice", 46, 512, 104, 940, "orbitron", .04, halo=8)
        if len(p["lines"]) == 1:
            line(s, p["lines"][0], p["style"], 230, 512, 420, 950)
        else:
            line(s, p["lines"][0], p["style"], 180, 512, 318, 950)
            line(s, p["lines"][1], p["style"], 180, 512, 522, 950)
        line(s, p["info"], "gold", 38, 512, 606 if len(p["lines"]) == 2 else 540, 940, "orbitron", .03, halo=6)

    region(sheet, (0, 0, 1024, 640), opening)
    wait = "PRECALCULATING..." if p["opening"] > 20 else "LOADING..."
    region(sheet, (0, 640, 1024, 760), lambda s: line(s, wait, "ice", 70, 512, 96, 940, track=.08, halo=8, shadow=4))
    region(sheet, (0, 760, 1024, 888), lambda s: line(s, p["sign"], "gold", 84, 512, 108, 980, halo=6, shadow=4))
    text = "%s  +  %s  +  ON A REAL AMIGA 4000" % (p["sign"], p["info"].replace("  +  ", "  "))
    sheet.paste(label(text), (0, 888))
    # a block the shader reads: the black bands of the program, in thousandths (red = top, green = bottom)
    sheet.paste((round(p["band_top"] * 1000), round(p["band_bottom"] * 1000), 0, 255), (0, 1016, 16, 1024))
    return sheet


MESSAGES = ["THE 68060 IS DOING ITS SUMS", "BUILDING SINE TABLES", "DECRUNCHING THE GRAPHICS",
            "PLEASE DO NOT DISTURB THE CPU", "COUNTING EVERY PARTICLE", "NO GRAPHICS CARD WAS HARMED",
            "ALMOST THERE... HONEST", "HERE COMES THE GOLD"]


def precalc():
    """Eight lines of 1024 x 128: what the long opening of Concrete says while the Amiga calculates."""
    sheet = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    for i, text in enumerate(MESSAGES):
        region(sheet, (0, i * 128, 1024, i * 128 + 128),
               lambda s: line(s, text, "gold", 56, 512, 90, 980, halo=7, shadow=4))
    return sheet


def coin():
    sheet = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))

    def title(s):
        line(s, "AMIGA", "copper", 210, 512, 232, 980)
        line(s, "ARCADE", "neon", 210, 512, 468, 980)

    region(sheet, (0, 0, 1024, 512), title)
    region(sheet, (0, 512, 1024, 640), lambda s: line(s, "INSERT COIN", "gold", 76, 512, 100, 940, track=.08, halo=8, shadow=5))
    region(sheet, (0, 640, 1024, 760), lambda s: line(s, "THE AMIGA RUNS THIS SHOW", "ice", 50, 512, 82, 990, "orbitron", .03, halo=7))
    region(sheet, (0, 760, 1024, 888), lambda s: line(s, "GAME OVER", "copper", 96, 512, 112, 990, halo=8, shadow=5))
    sheet.paste(label("THE AMIGA RUNS THIS SHOW  +  NOBODY TOUCHES THE JOYSTICK  +  REAL GAMES AND DEMOS"), (0, 888))
    return sheet


GREETS = [   # (text, style, cap, font); a number = a gap; None = the next of the three pictures
    ("THANK YOU", "gold", 96, "bungee"), ("AMIGA 4000", "copper", 120, "bungee"),
    ("FOR PLAYING ALL BY YOURSELF", "ice", 42, "orbitron"), 110,
    ("THE GAMES", "neon", 66, "bungee"), 40,
    ("MONKEY ISLAND", "gold", 62, "bungee"), ("LUCASFILM GAMES  1990", "ice", 34, "orbitron"), 40,
    ("BENEATH A STEEL SKY", "gold", 62, "bungee"), ("REVOLUTION SOFTWARE  1994", "ice", 34, "orbitron"),
    None,
    ("THE SETTLERS", "gold", 62, "bungee"), ("BLUE BYTE  1993", "ice", 34, "orbitron"), 40,
    ("WORMS", "gold", 62, "bungee"), ("TEAM17 / OCEAN  1997", "ice", 34, "orbitron"), 110,
    ("THE DEMOS", "neon", 66, "bungee"), 40,
    ("THE BLACK LOTUS", "gold", 62, "bungee"), ("REQUIEM  +  PERFECT CIRCLE", "ice", 34, "orbitron"), 40,
    ("LOONIES", "gold", 62, "bungee"), ("CYBERCINEMATASTIC", "ice", 34, "orbitron"),
    None,
    ("EPHIDRENA", "gold", 62, "bungee"), ("CONCRETE", "ice", 34, "orbitron"), 40,
    ("AND", "ice", 34, "orbitron"), ("ARLA", "gold", 62, "bungee"), 130,
    ("GREETINGS TO EVERY CODER", "ice", 40, "orbitron"), ("PIXEL ARTIST AND MUSICIAN", "ice", 40, "orbitron"),
    ("WHO MADE 2 MB DO THIS", "copper", 58, "bungee"), 150,
    ("SEE YOU IN THE NEXT LOOP", "neon", 52, "bungee"),
]


def greets():
    sheets, y = [Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))], 0
    for item in GREETS:
        if item is None:
            sheets.append(Image.new("RGBA", (1024, 1024), (0, 0, 0, 0)))
            y = 0
        elif isinstance(item, int):
            y += item
        else:
            text, style, cap, name = item
            y += int(cap * 1.45)
            assert y < 1012, ("greetings do not fit", text, y)
            line(sheets[-1], text, style, cap, 512, y, 940, name, halo=max(4, cap // 12), shadow=max(2, cap // 18))
    assert len(sheets) == 3
    return sheets


def main(only):
    OUT.mkdir(exist_ok=True)
    done = 0
    for p in PROGRAMS:
        if not only or p["key"] in only:
            card(p).save(OUT / ("aa_t_%s.png" % p["key"]), optimize=True)
            done += 1
    if not only or "coin" in only:
        coin().save(OUT / "aa_coin.png", optimize=True)
        for i, sheet in enumerate(greets(), 1):
            sheet.save(OUT / ("aa_greets%d.png" % i), optimize=True)
        precalc().save(OUT / "aa_precalc.png", optimize=True)
        done += 5
    print(done, "pictures in", OUT)


if __name__ == "__main__":
    main(sys.argv[1:])
