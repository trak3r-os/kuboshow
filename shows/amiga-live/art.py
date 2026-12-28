"""Draws everything "Amiga Live" puts on the Amiga's screen and writes it as C data.

    python3 art.py [--preview DIR]        writes src/art_font.h, src/art_ball.h and src/art_fall.h

The font is ours: each letter is a few thick round strokes on a small grid, rasterised here (with PIL) into three
1-bit layers: the face, the rim of light on its top left, and the dark outline with its depth underneath. Every layer
is stored as columns 4 pixels wide (that is what the sine scroller moves), run-length packed.
"""
import argparse
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
H = 180                 # rows of a letter
SS = 4                  # supersampling
UNIT = 10.0             # pixels per grid unit
TOP = 44                # pixel row of the centre line at the top of a capital
STROKE = 28
RIM, DEPTH = 5, 8

# ------------------------------------------------------------------ strokes (grid: y 0 = cap top, 10 = baseline)
def arc(cx, cy, rx, ry, a0, a1, n=28):
    """Points of an ellipse arc, degrees, 0 = right, 90 = down."""
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def L(*p):
    return list(p)


O_RING = arc(3, 3, 3, 3, 180, 360) + arc(3, 7, 3, 3, 0, 180) + [(0, 3)]
GLYPHS = {
    "A": (6.4, [L((0, 10), (0, 3.2)) + arc(3.2, 3.2, 3.2, 3.2, 180, 360) + [(6.4, 10)], L((0, 6.4), (6.4, 6.4))]),
    "B": (6, [L((0, 0), (0, 10)), L((0, 0), (3.4, 0)) + arc(3.4, 2.4, 2.3, 2.4, 270, 450) + [(0, 4.8)],
              L((0, 4.8), (3.6, 4.8)) + arc(3.6, 7.4, 2.4, 2.6, 270, 450) + [(0, 10)]]),
    "C": (6, [arc(3, 3, 3, 3, 340, 180) + arc(3, 7, 3, 3, 180, 20)]),
    "D": (6, [L((0, 0), (2.6, 0)) + arc(2.6, 3.4, 3.4, 3.4, 270, 360) + arc(2.6, 6.6, 3.4, 3.4, 0, 90) +
              [(0, 10), (0, 0)]]),
    "E": (5.4, [L((5.4, 0), (0, 0), (0, 10), (5.4, 10)), L((0, 5), (4.4, 5))]),
    "F": (5.4, [L((5.4, 0), (0, 0), (0, 10)), L((0, 5), (4.4, 5))]),
    "G": (6.2, [arc(3.1, 3, 3.1, 3, 340, 180) + arc(3.1, 7, 3.1, 3, 180, 0) + [(6.2, 5.8), (3.8, 5.8)]]),
    "H": (6, [L((0, 0), (0, 10)), L((6, 0), (6, 10)), L((0, 5), (6, 5))]),
    "I": (0, [L((0, 0), (0, 10))]),
    "J": (5, [L((5, 0), (5, 7.4)) + arc(2.5, 7.4, 2.5, 2.6, 0, 180)]),
    "K": (6, [L((0, 0), (0, 10)), L((5.6, 0), (0, 6)), L((2.2, 4), (6, 10))]),
    "L": (5, [L((0, 0), (0, 10), (5, 10))]),
    "M": (8, [L((0, 10), (0, 0), (4, 5.6), (8, 0), (8, 10))]),
    "N": (6.2, [L((0, 10), (0, 0), (6.2, 10), (6.2, 0))]),
    "O": (6, [O_RING]),
    "P": (6, [L((0, 10), (0, 0), (3.2, 0)) + arc(3.2, 2.8, 2.8, 2.8, 270, 450) + [(0, 5.6)]]),
    "Q": (6.2, [O_RING, L((3.6, 7.2), (6.6, 10.6))]),
    "R": (6, [L((0, 10), (0, 0), (3.2, 0)) + arc(3.2, 2.7, 2.8, 2.7, 270, 450) + [(0, 5.4)], L((3, 5.4), (6, 10))]),
    "S": (6, [arc(3, 2.55, 3, 2.55, 345, 90) + arc(3, 7.55, 3, 2.45, 270, 525)]),
    "T": (6, [L((0, 0), (6, 0)), L((3, 0), (3, 10))]),
    "U": (6, [L((0, 0), (0, 7)) + arc(3, 7, 3, 3, 180, 0) + [(6, 0)]]),
    "V": (6.4, [L((0, 0), (3.2, 10), (6.4, 0))]),
    "W": (9, [L((0, 0), (2.1, 10), (4.5, 2.6), (6.9, 10), (9, 0))]),
    "X": (6, [L((0, 0), (6, 10)), L((6, 0), (0, 10))]),
    "Y": (6.4, [L((0, 0), (3.2, 5.2), (6.4, 0)), L((3.2, 5.2), (3.2, 10))]),
    "Z": (6, [L((0, 0), (6, 0), (0, 10), (6, 10))]),
    "0": (6, [O_RING, L((4.2, 3.4), (1.8, 6.6))]),
    "1": (3.4, [L((0, 2.2), (2.6, 0), (2.6, 10)), L((0.4, 10), (3.4, 10))]),
    "2": (6, [arc(3, 2.8, 3, 2.8, 180, 390) + [(0, 10), (6, 10)]]),
    "3": (6, [arc(2.8, 2.45, 2.8, 2.45, 200, 450) + [(1.8, 4.9)], L((1.8, 4.9), (3, 4.9)) + arc(3, 7.45, 3, 2.55, 270, 520)]),
    "4": (6.4, [L((4.6, 10), (4.6, 0), (0, 7), (6.4, 7))]),
    "5": (6, [L((5.6, 0), (0.6, 0), (0.2, 4.8)) + arc(2.9, 6.8, 3.1, 3.2, 230, 510)]),
    "6": (6, [L((4.8, 0)) + arc(3, 4.4, 3, 4.4, 250, 180) + [(0, 6.9)], arc(3, 6.9, 3, 3.1, 180, 540)]),
    "7": (6, [L((0, 0), (6, 0), (2.2, 10))]),
    "8": (6, [arc(3, 2.4, 2.7, 2.4, 90, 450), arc(3, 7.4, 3, 2.6, 270, 630)]),
    "9": (6, [arc(3, 3.1, 3, 3.1, 0, 360), L((6, 3.1), (6, 5.6)) + arc(3, 5.6, 3, 4.4, 0, 110)]),
    "!": (0, [L((0, 0), (0, 6.2)), L((0, 10), (0, 10.01))]),
    "?": (5.6, [arc(2.8, 2.7, 2.8, 2.7, 180, 420) + [(2.8, 5.9), (2.8, 6.7)], L((2.8, 10), (2.8, 10.01))]),
    ".": (0, [L((0, 10), (0, 10.01))]),
    ",": (0.8, [L((0.8, 9.8), (0, 12.2))]),
    ":": (0, [L((0, 3), (0, 3.01)), L((0, 8.4), (0, 8.41))]),
    ";": (0.8, [L((0.8, 3), (0.8, 3.01)), L((0.8, 8.6), (0, 11.6))]),
    "-": (3.4, [L((0, 5.4), (3.4, 5.4))]),
    "_": (5, [L((0, 10.6), (5, 10.6))]),
    "+": (5.4, [L((0, 5.2), (5.4, 5.2)), L((2.7, 2.5), (2.7, 7.9))]),
    "=": (5, [L((0, 3.4), (5, 3.4)), L((0, 7), (5, 7))]),
    "*": (5, [L((2.5, 1.4), (2.5, 7)), L((0, 2.8), (5, 5.6)), L((5, 2.8), (0, 5.6))]),
    "/": (4.6, [L((0, 10), (4.6, 0))]),
    "\\": (4.6, [L((0, 0), (4.6, 10))]),
    "'": (0, [L((0, 0), (0, 2))]),
    '"': (3.4, [L((0, 0), (0, 2)), L((3.4, 0), (3.4, 2))]),
    "(": (2.6, [arc(3.6, 5, 3.6, 6, 125, 235)]),
    ")": (2.6, [arc(-1, 5, 3.6, 6, -55, 55)]),
    "[": (2.6, [L((2.6, 0), (0, 0), (0, 10), (2.6, 10))]),
    "]": (2.6, [L((0, 0), (2.6, 0), (2.6, 10), (0, 10))]),
    "#": (6.4, [L((2.4, 0.4), (1.2, 9.6)), L((5.2, 0.4), (4, 9.6)), L((0.4, 3.2), (6.4, 3.2)), L((0, 6.8), (6, 6.8))]),
    "$": (6, [arc(3, 3.05, 3, 2.05, 345, 90) + arc(3, 6.95, 3, 1.85, 270, 525), L((3, -0.6), (3, 10.6))]),
    "%": (7, [arc(1.3, 2, 1.3, 2, 0, 360), arc(5.7, 8, 1.3, 2, 0, 360), L((6.4, 0), (0.6, 10))]),
    "&": (6.6, [L((6.4, 10), (1.2, 3.4)) + arc(2.8, 2.2, 1.9, 2.2, 150, 390) + [(1, 6.2)] +
                arc(2.8, 7.5, 2.8, 2.5, 210, 45) + [(6.4, 5.6)]]),
    "<": (4.4, [L((4.4, 1.8), (0, 5.2), (4.4, 8.6))]),
    ">": (4.4, [L((0, 1.8), (4.4, 5.2), (0, 8.6))]),
    "@": (8, [arc(4, 5, 4, 5.2, 50, 360) + arc(6.6, 5, 1.4, 1.8, 0, 180) + [(5.2, 3.4)], arc(3.7, 5, 1.5, 1.8, 0, 360)]),
}


def flip(c):
    """¿ and ¡: the sign turned upside down."""
    w, strokes = GLYPHS[c]
    return w, [[(w - x, 10 - y) for x, y in s] for s in strokes]


GLYPHS["¿"] = flip("?")
GLYPHS["¡"] = flip("!")


THIN = {"@": 12, "%": 16, "#": 17, "$": 18, "*": 20, "&": 24}      # busy signs need a finer stroke


def raster(strokes, accent=None, width=0, stroke=STROKE):
    """The face of a letter as a supersampled mask."""
    x0 = STROKE / 2 + RIM + 3
    W = int(x0 * 2 + width * UNIT + DEPTH)
    W = (W + 3) // 4 * 4
    im = Image.new("L", (W * SS, H * SS), 0)
    d = ImageDraw.Draw(im)

    def pen(pts, thick):
        pts = [(x * SS, y * SS) for x, y in pts]
        r = thick * SS / 2
        d.line(pts, fill=255, width=int(thick * SS), joint="curve")
        for x, y in pts:
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    for s in strokes:
        pen([(x0 + x * UNIT, TOP + y * UNIT) for x, y in s], stroke)
    cx = x0 + width * UNIT / 2
    if accent == "acute":
        pen([(cx - 7, 21), (cx + 9, 9)], 15)
    elif accent == "grave":
        pen([(cx - 9, 9), (cx + 7, 21)], 15)
    elif accent == "tilde":
        pen([(cx - 24 + i * 3, 15 + 6 * math.sin(math.pi * 2 * i / 16 + math.pi)) for i in range(17)], 12)
    elif accent == "umlaut":
        for dx in (-17, 17):
            pen([(cx + dx, 15), (cx + dx, 15.1)], 18)
    elif accent == "circ":
        pen([(cx - 15, 21), (cx, 9), (cx + 15, 21)], 13)
    elif accent == "cedilla":
        pen([(cx + 1, 152), (cx + 4, 165), (cx - 9, 169)], 13)
    return im


def layers(face_ss):
    """face, rim of light, outline+depth: 1-bit images."""
    face = face_ss.resize((face_ss.width // SS, H), Image.LANCZOS).point(lambda v: 255 if v > 127 else 0)
    fat = face.filter(ImageFilter.MaxFilter(RIM * 2 + 1))
    out = fat.copy()
    for k in range(1, DEPTH + 1):
        shifted = Image.new("L", fat.size, 0)
        shifted.paste(fat, (k, k))
        out = ImageChops.lighter(out, shifted)
    shifted = Image.new("L", face.size, 0)
    shifted.paste(face, (4, 5))
    light = ImageChops.subtract(face, shifted)
    return face, light, out


def special(kind):
    """Pictures that stand for emoji: heart, star, smiley, note."""
    W = 148
    im = Image.new("L", (W * SS, H * SS), 0)
    d = ImageDraw.Draw(im)
    s = lambda pts: [(x * SS, y * SS) for x, y in pts]
    cx, cy = 70, 94
    if kind == "heart":
        pts = []
        for i in range(200):
            t = math.pi * 2 * i / 200
            x = 16 * math.sin(t) ** 3
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * 3.9, cy - 6 + y * 3.9))
        d.polygon(s(pts), fill=255)
    elif kind == "star":
        d.polygon(s([(cx + (64 if i % 2 == 0 else 28) * math.sin(math.pi * i / 5),
                      cy + 4 - (64 if i % 2 == 0 else 28) * math.cos(math.pi * i / 5)) for i in range(10)]), fill=255)
    elif kind == "smile":
        d.ellipse([(cx - 62) * SS, (cy - 62) * SS, (cx + 62) * SS, (cy + 62) * SS], fill=255)
        for dx in (-22, 22):
            d.ellipse([(cx + dx - 9) * SS, (cy - 32) * SS, (cx + dx + 9) * SS, (cy - 6) * SS], fill=0)
        d.arc([(cx - 38) * SS, (cy - 34) * SS, (cx + 38) * SS, (cy + 40) * SS], 30, 150, fill=0, width=13 * SS)
    elif kind == "note":
        d.ellipse([(cx - 50) * SS, (cy + 26) * SS, (cx - 6) * SS, (cy + 60) * SS], fill=255)
        d.ellipse([(cx + 14) * SS, (cy + 14) * SS, (cx + 58) * SS, (cy + 48) * SS], fill=255)
        d.line(s([(cx - 15, cy + 42), (cx - 15, cy - 50), (cx + 49, cy - 62), (cx + 49, cy + 30)]), fill=255, width=19 * SS)
    return im


ACCENTED = {"Á": ("A", "acute"), "É": ("E", "acute"), "Í": ("I", "acute"), "Ó": ("O", "acute"), "Ú": ("U", "acute"),
            "Ü": ("U", "umlaut"), "Ñ": ("N", "tilde"), "Ç": ("C", "cedilla"), "À": ("A", "grave"), "È": ("E", "grave"),
            "Ì": ("I", "grave"), "Ò": ("O", "grave"), "Ù": ("U", "grave"), "Ö": ("O", "umlaut"), "Ä": ("A", "umlaut"),
            "Ï": ("I", "umlaut"), "Ë": ("E", "umlaut"), "Â": ("A", "circ"), "Ê": ("E", "circ"), "Î": ("I", "circ"),
            "Ô": ("O", "circ"), "Û": ("U", "circ")}
SPECIALS = {0x80: "heart", 0x81: "star", 0x82: "smile", 0x83: "note"}     # bytes of the protocol, not Latin-1 text


def font():
    """code -> (face, light, outline) images."""
    out = {}
    for c, (w, strokes) in GLYPHS.items():
        out[ord(c)] = layers(raster(strokes, None, w, THIN.get(c, STROKE)))
    for c, (base, accent) in ACCENTED.items():
        w, strokes = GLYPHS[base]
        out[ord(c)] = layers(raster(strokes, accent, w))
    for code, kind in SPECIALS.items():
        out[code] = layers(special(kind))
    return out


def columns(im):
    """The image as 4-pixel columns; each row is a nibble written in both halves of a byte."""
    px = im.load()
    for x in range(0, im.width, 4):
        col = []
        for y in range(im.height):
            n = 0
            for i in range(4):
                n = n << 1 | (1 if px[x + i, y] else 0)
            col.append(n * 17)
        yield col


def pack(col):
    """(count, value) pairs, a count of 0 ends the column; trailing zeros are left out."""
    end = len(col)
    while end and not col[end - 1]:
        end -= 1
    out, i = [], 0
    while i < end:
        j = i
        while j < end and col[j] == col[i] and j - i < 255:
            j += 1
        out += [j - i, col[i]]
        i = j
    return out + [0]


def c_bytes(name, data, kind="unsigned char"):
    lines = ["static const %s %s[%d] = {" % (kind, name, len(data))]
    for i in range(0, len(data), 24):
        lines.append(" " + ",".join(str(v) for v in data[i:i + 24]) + ",")
    return "\n".join(lines) + "\n};\n"


def write_font(out):
    glyphs = font()
    data, index = [], []
    for code in sorted(glyphs):
        face, light, out_ = glyphs[code]
        planes = [list(columns(im)) for im in (face, out_, light)]          # bit 0, 1, 2 of the playfield
        index.append((code, len(planes[0]), len(data)))
        for c in range(len(planes[0])):
            for p in range(3):
                data += pack(planes[p][c])
    text = "/* written by art.py: the demo font of Amiga Live, %d letters */\n#define FONT_H %d\n" % (len(index), H)
    text += "#define FONT_N %d\n" % len(index)
    text += "static const struct { unsigned char code, cols; unsigned long at; } font_index[FONT_N] = {\n"
    text += "".join(" {%d,%d,%d},\n" % i for i in index) + "};\n" + c_bytes("font_data", data)
    out.write_text(text)
    return glyphs, len(data)


# ------------------------------------------------------------------ the Boing ball: 8 turns of it, 2 bitplanes
BALL = 96
FRAMES = 8


def ball_frames():
    frames = []
    r, tilt = BALL / 2 - 1, math.radians(-17)
    for f in range(FRAMES):
        im = Image.new("P", (BALL, BALL), 0)
        px = im.load()
        for y in range(BALL):
            for x in range(BALL):
                sx, sy = (x + .5 - BALL / 2) / r, (y + .5 - BALL / 2) / r
                if sx * sx + sy * sy > 1:
                    continue
                z = math.sqrt(1 - sx * sx - sy * sy)
                u = sx * math.cos(tilt) + sy * math.sin(tilt)
                v = -sx * math.sin(tilt) + sy * math.cos(tilt)
                lat = math.asin(max(-1, min(1, v)))
                lon = math.atan2(u, z) + f * math.radians(45) / FRAMES
                k = int((lon + math.pi) / math.radians(22.5)) + int((lat + math.pi / 2) / math.radians(22.5))
                px[x, y] = 1 + (k & 1)
        frames.append(im)
    return frames


def planes_of(im, depth):
    """Non-interleaved bitplanes of an indexed image, plane after plane."""
    px, out = im.load(), []
    for p in range(depth):
        for y in range(im.height):
            for x in range(0, im.width, 8):
                b = 0
                for i in range(8):
                    b = b << 1 | (px[x + i, y] >> p & 1)
                out.append(b)
    return out


def write_ball(out):
    frames = ball_frames()
    data = []
    for im in frames:
        data += planes_of(im, 2)
    out.write_text("/* written by art.py */\n#define BALL_SIZE %d\n#define BALL_FRAMES %d\n" % (BALL, FRAMES) +
                   c_bytes("ball_data", data))
    return frames


# ------------------------------------------------------------------ the waterfall: all of its movement is the palette
W_STATIC = [0x000, 0x103, 0x215, 0x437, 0x001, 0x122, 0x233, 0xfe9]     # sky x3, horizon, black, rock, rock lit, moon
WATER = [0x036, 0x047, 0x059, 0x06a, 0x17b, 0x28c, 0x5ad, 0x9df, 0xfff, 0xbef, 0x6be, 0x39c, 0x17a, 0x069, 0x058, 0x047]
FIRE = [0x500, 0x910, 0xd30, 0xf60, 0xf90, 0xfd2, 0xffa, 0xf80]
SKY, ROCK, W0, F0 = 0, 5, 8, 24


def fall_picture(glyphs):
    rnd = random.Random(7)
    W, Ht = 320, 256
    im = Image.new("P", (W, Ht), 0)
    px = im.load()
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    for y in range(Ht):                                             # evening sky, dithered
        v = min(2.999, max(0, (y - 20) / 55.0))
        for x in range(W):
            i = int(v) + ((v % 1) > (bayer[y % 4][x % 4] + .5) / 16)
            px[x, y] = min(3, i)
    d = ImageDraw.Draw(im)
    for _ in range(90):
        d.point((rnd.randrange(W), rnd.randrange(70)), 7)
    d.ellipse((262, 18, 298, 54), 7)
    d.ellipse((253, 12, 287, 46), 1)
    ridge = lambda x0, x1, y0, rough: [(x0 + (x1 - x0) * i / 14, y0 + rnd.uniform(-rough, rough)) for i in range(15)]
    left = ridge(0, 112, 66, 9)
    right = ridge(188, 320, 80, 9)
    d.polygon(left + [(104, 120), (118, 196), (0, 196)], 5)
    d.polygon(right + [(320, 196), (178, 196), (196, 110)], 5)
    d.rectangle((100, 70, 200, 196), 4)
    for _ in range(420):                                            # lit faces of the rocks
        x, y = rnd.randrange(W), rnd.randrange(70, 190)
        if px[x, y] == 5 and (x < 108 or x > 194):
            d.line((x, y, x + rnd.randrange(3, 11), y + rnd.randrange(-1, 3)), 6 if rnd.random() < .7 else 4)
    # the fall: each column of water has its own phase, so that the cycling pulls streaks down
    phase = [rnd.randrange(16) for _ in range(W)]
    for x in range(108, 193):
        streak = phase[x] if x % 3 == 0 else (phase[x - x % 3] + rnd.randrange(3))
        for y in range(72, 192):
            edge = 108 + 6 * math.sin(y * .07), 190 - 5 * math.sin(y * .05 + 1)
            if edge[0] <= x <= edge[1]:
                px[x, y] = W0 + int(streak + y * (0.55 + (y - 72) / 260.0)) % 16
    for x in range(106, 196):                                       # the lip
        px[x, 71] = px[x, 72] = W0 + 8 if rnd.random() < .6 else W0 + 7
    for y in range(192, Ht):                                        # the pool: rings running outwards
        for x in range(W):
            dist = math.hypot((x - 150) / 1.0, (y - 190) * 3.2)
            px[x, y] = W0 + int(dist / 3.0 - rnd.random() * 1.4) % 16 if (y % 2 == 0 or dist < 70) else (1 if y > 222 else 2)
    for _ in range(1500):                                           # foam and spray
        x, y = int(rnd.gauss(150, 26)), int(rnd.gauss(191, 5))
        if 0 <= x < W and 0 <= y < Ht:
            px[x, y] = W0 + rnd.randrange(6, 11)
    d.polygon([(214, 256), (226, 214), (262, 204), (320, 208), (320, 256)], 4)
    for i in range(-3, 4):                                          # logs
        d.line((268 - i * 6, 221, 268 + i * 6, 213), 5, 3)
    for x in range(250, 288):                                       # the fire: index rises as y falls
        u = (x - 269) / 19.0
        top = 214 - (1 - u * u) * (34 + 10 * math.sin(x * .9) + rnd.uniform(-4, 4))
        for y in range(int(top), 216):
            heat = (215 - y) / max(1.0, 215 - top)
            if heat < .93 or rnd.random() < .5:
                px[x, y] = F0 + int(-y / 3.0 + math.sin(x * .7) * 2 + abs(u) * 3 + rnd.random()) % 8
    for _ in range(46):
        px[int(rnd.gauss(269, 12)), rnd.randrange(150, 196)] = F0 + rnd.randrange(8)
    # the title, in our own letters, standing still
    word = "AMIGA"
    faces = [glyphs[ord(c)] for c in word]
    total = sum(f[0].width - 10 for f in faces)
    title = Image.new("P", (total + 16, H), 255)
    mask = Image.new("L", title.size, 0)
    x = 0
    for face, light, out in faces:
        title.paste(4, (x, 0), out)
        title.paste(3, (x, 0), face)
        title.paste(7, (x, 0), light)
        mask.paste(255, (x, 0), out)
        x += face.width - 10
    small = (title.width * 2 // 5, H * 2 // 5)
    title, mask = title.resize(small, Image.NEAREST), mask.resize(small, Image.NEAREST)
    im.paste(title, ((W - small[0]) // 2, 1), mask)
    return im


def write_fall(out, glyphs):
    im = fall_picture(glyphs)
    pal = W_STATIC + WATER + FIRE
    text = "/* written by art.py */\n#define FALL_W %d\n#define FALL_H %d\n" % im.size
    text += c_bytes("fall_pal", pal, "unsigned short") + c_bytes("fall_data", planes_of(im, 5))
    out.write_text(text)
    return im, pal


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="also write PNG previews there")
    args = ap.parse_args()
    glyphs, size = write_font(HERE / "src" / "art_font.h")
    frames = write_ball(HERE / "src" / "art_ball.h")
    fall, pal = write_fall(HERE / "src" / "art_fall.h", glyphs)
    print("font: %d letters, %d bytes" % (len(glyphs), size))
    if args.preview:
        d = Path(args.preview)
        sheet = Image.new("RGB", (1600, 1120), (20, 24, 70))
        x = y = 0
        for code in sorted(glyphs):
            face, light, out = glyphs[code]
            if x + face.width > sheet.width:
                x, y = 0, y + H + 4
            sheet.paste((0, 0, 0), (x, y), out)
            sheet.paste((255, 170, 30), (x, y), face)
            sheet.paste((255, 255, 210), (x, y), light)
            x += face.width
        sheet.save(d / "font.png")
        fall.putpalette([((v >> s) & 15) * 17 for v in pal for s in (8, 4, 0)])
        fall.convert("RGB").resize((960, 768), Image.NEAREST).save(d / "fall.png")
        frames[0].putpalette([40, 40, 60, 220, 20, 30, 250, 250, 250])
        frames[0].convert("RGB").resize((384, 384), Image.NEAREST).save(d / "ball.png")
