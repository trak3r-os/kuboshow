import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon pulse rings"
TAGS = ["rings", "neon", "abstract", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

_rng = random.Random(7)


def _ring_points(cx, cy, r, n, phase, dash_frac):
    pts = []
    for i in range(n):
        a = phase + (i / n) * math.pi * 2
        if (i % 2) == 0:
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        else:
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    cx, cy = 0.5, 0.5

    # periodic quantities
    pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 2 * t)          # thickness pulse
    rot1 = 2 * math.pi * t                                     # ring 1 rotation
    rot2 = -2 * math.pi * 2 * t                                # ring 2 opposite, faster
    rot3 = 2 * math.pi * 3 * t                                 # ring 3
    bob = 0.02 * math.sin(2 * math.pi * t)                     # subtle vertical bob

    # palette
    cyan = (0, 220, 255)
    magenta = (255, 40, 200)
    amber = (255, 180, 40)
    lime = (120, 255, 90)
    white = (255, 255, 255)

    def dark(c):
        return (int(c[0] * 0.25), int(c[1] * 0.25), int(c[2] * 0.25))

    def light(c):
        return (min(255, int(c[0] + 90)), min(255, int(c[1] + 90)), min(255, int(c[2] + 90)))

    # ---- Ring 1: outer cyan dashed ring ----
    r1 = 0.36
    w1 = 0.055 + 0.035 * pulse
    n1 = 24
    pts1 = []
    for i in range(n1):
        a = rot1 + (i / n1) * math.pi * 2
        if i % 2 == 0:
            pts1.append((cx + r1 * math.cos(a), cy + bob + r1 * math.sin(a)))
    # outline
    for p in pts1:
        d.ellipse([*P(p[0] - w1 * 0.5, p[1] - w1 * 0.5),
                   *P(p[0] + w1 * 0.5, p[1] + w1 * 0.5)], fill=dark(cyan) + (255,))
    for p in pts1:
        d.ellipse([*P(p[0] - w1 * 0.35, p[1] - w1 * 0.35),
                   *P(p[0] + w1 * 0.35, p[1] + w1 * 0.35)], fill=cyan + (255,))
    # highlight on upper-left of each dash
    for p in pts1:
        d.ellipse([*P(p[0] - w1 * 0.25, p[1] - w1 * 0.25),
                   *P(p[0] - w1 * 0.05, p[1] - w1 * 0.05)], fill=light(cyan) + (255,))

    # ---- Ring 2: magenta dashed ring, opposite direction ----
    r2 = 0.26
    w2 = 0.045 + 0.03 * pulse
    n2 = 20
    pts2 = []
    for i in range(n2):
        a = rot2 + (i / n2) * math.pi * 2
        if i % 2 == 0:
            pts2.append((cx + r2 * math.cos(a), cy + bob + r2 * math.sin(a)))
    for p in pts2:
        d.ellipse([*P(p[0] - w2 * 0.5, p[1] - w2 * 0.5),
                   *P(p[0] + w2 * 0.5, p[1] + w2 * 0.5)], fill=dark(magenta) + (255,))
    for p in pts2:
        d.ellipse([*P(p[0] - w2 * 0.35, p[1] - w2 * 0.35),
                   *P(p[0] + w2 * 0.35, p[1] + w2 * 0.35)], fill=magenta + (255,))
    for p in pts2:
        d.ellipse([*P(p[0] - w2 * 0.25, p[1] - w2 * 0.25),
                   *P(p[0] - w2 * 0.05, p[1] - w2 * 0.05)], fill=light(magenta) + (255,))

    # ---- Ring 3: amber solid-ish ring with pulsing thickness ----
    r3 = 0.16
    w3 = 0.035 + 0.025 * pulse
    n3 = 16
    pts3 = []
    for i in range(n3):
        a = rot3 + (i / n3) * math.pi * 2
        pts3.append((cx + r3 * math.cos(a), cy + bob + r3 * math.sin(a)))
    for p in pts3:
        d.ellipse([*P(p[0] - w3 * 0.5, p[1] - w3 * 0.5),
                   *P(p[0] + w3 * 0.5, p[1] + w3 * 0.5)], fill=dark(amber) + (255,))
    for p in pts3:
        d.ellipse([*P(p[0] - w3 * 0.35, p[1] - w3 * 0.35),
                   *P(p[0] + w3 * 0.35, p[1] + w3 * 0.35)], fill=amber + (255,))
    for p in pts3:
        d.ellipse([*P(p[0] - w3 * 0.25, p[1] - w3 * 0.25),
                   *P(p[0] - w3 * 0.05, p[1] - w3 * 0.05)], fill=light(amber) + (255,))

    # ---- Center lime core with pulse ----
    rc = 0.07 + 0.025 * pulse
    d.ellipse([*P(cx - rc, cy + bob - rc), *P(cx + rc, cy + bob + rc)], fill=dark(lime) + (255,))
    d.ellipse([*P(cx - rc * 0.8, cy + bob - rc * 0.8),
               *P(cx + rc * 0.8, cy + bob + rc * 0.8)], fill=lime + (255,))
    d.ellipse([*P(cx - rc * 0.5, cy + bob - rc * 0.6),
               *P(cx - rc * 0.1, cy + bob - rc * 0.2)], fill=light(lime) + (255,))

    # ---- Sparkles orbiting periodically ----
    for k in range(6):
        a = 2 * math.pi * t * (k + 1) + k * 0.7
        rr = 0.42
        sx = cx + rr * math.cos(a)
        sy = cy + bob + rr * math.sin(a)
        s = 0.012 + 0.008 * math.sin(2 * math.pi * t * 2 + k)
        col = white if k % 2 == 0 else cyan
        d.ellipse([*P(sx - s, sy - s), *P(sx + s, sy + s)], fill=col + (255,))
        d.ellipse([*P(sx - s * 0.5, sy - s * 0.5), *P(sx + s * 0.5, sy + s * 0.5)],
                  fill=white + (255,))

    return img.resize((CELL, CELL), Image.LANCZOS)
