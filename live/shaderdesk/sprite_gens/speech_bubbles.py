import math
import random
from PIL import Image, ImageDraw

TITLE = "Popping speech bubbles"
TAGS = ["bubbles", "speech", "pop", "neon", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

_rng = random.Random(7)


def _bubble(d, S, cx, cy, r, phase, hue):
    """Draw one speech bubble with outline, base fill, highlight and shade."""
    P = lambda x, y: (x * S, y * S)

    # periodic pop scale
    pop = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(2 * math.pi * phase))
    rr = r * pop
    if rr < 0.02:
        return

    # tail direction (periodic wobble)
    tail_ang = math.sin(2 * math.pi * phase + 1.3) * 0.35
    tx = cx + math.cos(tail_ang) * rr * 0.55
    ty = cy + rr * 0.95

    # dark outline (slightly larger bubble + tail)
    out_col = tuple(int(c * 0.35) for c in hue) + (255,)
    d.ellipse([*P(cx - rr * 1.08, cy - rr * 1.08), *P(cx + rr * 1.08, cy + rr * 1.08)], fill=out_col)
    d.polygon([
        P(cx - rr * 0.28, cy + rr * 0.72),
        P(cx + rr * 0.28, cy + rr * 0.72),
        P(tx, ty + rr * 0.30),
    ], fill=out_col)

    # base fill
    base = hue + (255,)
    d.ellipse([*P(cx - rr, cy - rr), *P(cx + rr, cy + rr)], fill=base)
    d.polygon([
        P(cx - rr * 0.24, cy + rr * 0.68),
        P(cx + rr * 0.24, cy + rr * 0.68),
        P(tx, ty),
    ], fill=base)

    # highlight (upper-left)
    hl = tuple(min(255, int(c * 1.35 + 40)) for c in hue) + (255,)
    d.ellipse([*P(cx - rr * 0.62, cy - rr * 0.72), *P(cx - rr * 0.10, cy - rr * 0.22)], fill=hl)

    # shade (lower-right crescent)
    sh = tuple(int(c * 0.55) for c in hue) + (255,)
    d.ellipse([*P(cx + rr * 0.15, cy + rr * 0.10), *P(cx + rr * 0.92, cy + rr * 0.82)], fill=sh)

    # three animated dots inside
    dot_col = (255, 255, 255, 255)
    for i in range(3):
        wob = math.sin(2 * math.pi * phase + i * 1.7) * rr * 0.10
        dx = cx + (i - 1) * rr * 0.42
        dy = cy + wob
        dr = rr * 0.13
        d.ellipse([*P(dx - dr, dy - dr), *P(dx + dr, dy + dr)], fill=dot_col)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # three bubbles in sequence, each with its own pop phase
    bubbles = [
        (0.30, 0.42, 0.17, 0.00, (60, 220, 255)),   # cyan
        (0.62, 0.30, 0.13, 0.33, (255, 80, 200)),   # magenta
        (0.50, 0.68, 0.15, 0.66, (255, 190, 60)),   # amber
    ]

    for cx, cy, r, phase, hue in bubbles:
        _bubble(d, S, cx, cy, r, phase + t * 1.0, hue)

    # small sparkles orbiting the bubbles (periodic)
    spark_col = (255, 255, 255, 255)
    for i in range(6):
        ang = 2 * math.pi * (t + i / 6.0)
        rad = 0.30 + 0.06 * math.sin(2 * math.pi * t + i)
        sx = 0.5 + math.cos(ang) * rad
        sy = 0.5 + math.sin(ang) * rad
        sr = 0.012 + 0.008 * (0.5 + 0.5 * math.sin(2 * math.pi * t + i * 2))
        d.ellipse([*P(sx - sr, sy - sr), *P(sx + sr, sy + sr)], fill=spark_col)

    return img.resize((CELL, CELL), Image.LANCZOS)
