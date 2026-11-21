import math
import random
from PIL import Image, ImageDraw

TITLE = "Flickering layered flame"
TAGS = ["flame", "fire", "neon", "loop", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

_rng = random.Random(7)


def _teardrop(cx, cy, w, h, sway):
    """Return a list of points forming a teardrop shape."""
    pts = []
    n = 24
    for i in range(n):
        a = (i / n) * math.pi * 2.0
        # base is wide at bottom, narrows to a point at top
        r = 1.0 - 0.5 * math.sin(a) if math.sin(a) > 0 else 1.0
        x = cx + w * math.cos(a) * r + sway * (1.0 - math.sin(a)) * 0.5
        y = cy - h * math.sin(a) * (1.0 if math.sin(a) > 0 else 0.6)
        pts.append((x, y))
    return pts


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic motion
    sway = math.sin(2 * math.pi * t) * 0.035
    sway2 = math.cos(2 * math.pi * 2 * t) * 0.02
    flick = 0.5 + 0.5 * math.sin(2 * math.pi * 3 * t)
    bob = math.sin(2 * math.pi * t) * 0.02

    base_y = 0.78 + bob
    base_x = 0.5

    # --- outer flame (red) ---
    cx1 = base_x + sway
    cy1 = base_y - 0.22
    w1 = 0.20
    h1 = 0.42 + flick * 0.04
    pts1 = _teardrop(cx1, cy1, w1, h1, sway)
    # dark outline
    outline1 = [(x + 0.012, y + 0.012) for x, y in pts1]
    d.polygon([P(x, y) for x, y in outline1], fill=(120, 10, 20, 255))
    # base fill
    d.polygon([P(x, y) for x, y in pts1], fill=(220, 30, 40, 255))
    # highlight (upper-left)
    hl1 = _teardrop(cx1 - 0.06, cy1 - 0.05, w1 * 0.55, h1 * 0.7, sway * 0.5)
    d.polygon([P(x, y) for x, y in hl1], fill=(255, 120, 130, 255))
    # shade (lower-right)
    sh1 = _teardrop(cx1 + 0.07, cy1 + 0.03, w1 * 0.45, h1 * 0.6, sway * 0.3)
    d.polygon([P(x, y) for x, y in sh1], fill=(150, 15, 25, 255))

    # --- middle flame (orange) ---
    cx2 = base_x + sway2
    cy2 = base_y - 0.18
    w2 = 0.14
    h2 = 0.32 + flick * 0.03
    pts2 = _teardrop(cx2, cy2, w2, h2, sway * 1.2)
    outline2 = [(x + 0.010, y + 0.010) for x, y in pts2]
    d.polygon([P(x, y) for x, y in outline2], fill=(140, 60, 10, 255))
    d.polygon([P(x, y) for x, y in pts2], fill=(255, 140, 30, 255))
    hl2 = _teardrop(cx2 - 0.04, cy2 - 0.04, w2 * 0.55, h2 * 0.65, sway * 0.4)
    d.polygon([P(x, y) for x, y in hl2], fill=(255, 200, 100, 255))
    sh2 = _teardrop(cx2 + 0.05, cy2 + 0.02, w2 * 0.45, h2 * 0.55, sway * 0.3)
    d.polygon([P(x, y) for x, y in sh2], fill=(200, 90, 20, 255))

    # --- inner flame (yellow) ---
    cx3 = base_x + sway * 1.5
    cy3 = base_y - 0.14
    w3 = 0.09
    h3 = 0.22 + flick * 0.02
    pts3 = _teardrop(cx3, cy3, w3, h3, sway * 1.6)
    outline3 = [(x + 0.008, y + 0.008) for x, y in pts3]
    d.polygon([P(x, y) for x, y in outline3], fill=(160, 120, 10, 255))
    d.polygon([P(x, y) for x, y in pts3], fill=(255, 230, 60, 255))
    hl3 = _teardrop(cx3 - 0.03, cy3 - 0.03, w3 * 0.5, h3 * 0.6, sway * 0.5)
    d.polygon([P(x, y) for x, y in hl3], fill=(255, 255, 180, 255))

    # --- base glow / ember ---
    glow_r = 0.10 + flick * 0.02
    d.ellipse([*P(base_x - glow_r, base_y - glow_r * 0.4),
               *P(base_x + glow_r, base_y + glow_r * 0.4)],
              fill=(255, 80, 40, 120))

    # --- sparkles ---
    for i in range(5):
        phase = (i / 5.0) * math.pi * 2.0
        sx = base_x + math.sin(2 * math.pi * t + phase) * 0.18
        sy = base_y - 0.30 + math.cos(2 * math.pi * t + phase) * 0.12
        sr = 0.012 + 0.008 * (0.5 + 0.5 * math.sin(2 * math.pi * 4 * t + phase))
        d.ellipse([*P(sx - sr, sy - sr), *P(sx + sr, sy + sr)],
                  fill=(255, 220, 120, 200))

    return img.resize((CELL, CELL), Image.LANCZOS)
