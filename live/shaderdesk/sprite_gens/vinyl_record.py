import math
import random
from PIL import Image, ImageDraw

TITLE = "Spinning vinyl record"
TAGS = ["vinyl", "record", "music", "retro", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

_rng = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic quantities
    spin = 2.0 * math.pi * t            # record rotation
    sway = math.sin(2.0 * math.pi * t)  # tonearm sway
    bob = math.sin(2.0 * math.pi * 2.0 * t)  # subtle vertical bob

    cx, cy = 0.50, 0.52 + 0.012 * bob
    R = 0.34                            # outer record radius

    # ---- record body (dark outline) ----
    d.ellipse([*P(cx - R - 0.012, cy - R - 0.012), *P(cx + R + 0.012, cy + R + 0.012)],
              fill=(10, 6, 20, 255))

    # ---- record base fill (deep magenta/indigo) ----
    d.ellipse([*P(cx - R, cy - R), *P(cx + R, cy + R)],
              fill=(60, 20, 80, 255))

    # ---- grooves: concentric rings (rotating slightly with spin) ----
    for i in range(9):
        rr = R * (0.30 + i * 0.075)
        # groove ring drawn as a thin ellipse outline
        d.ellipse([*P(cx - rr, cy - rr), *P(cx + rr, cy + rr)],
                  outline=(120, 60, 160, 200), width=max(1, int(S * 0.006)))

    # ---- rotating highlight streak on grooves ----
    # a thin arc-like wedge that rotates with spin
    streak_r = R * 0.72
    ang = spin
    sx = cx + math.cos(ang) * streak_r * 0.55
    sy = cy + math.sin(ang) * streak_r * 0.55
    # highlight ellipse (lighter)
    d.ellipse([*P(sx - 0.05, sy - 0.05), *P(sx + 0.05, sy + 0.05)],
              fill=(255, 180, 240, 220))
    # small secondary streak
    ang2 = spin + math.pi * 0.6
    sx2 = cx + math.cos(ang2) * streak_r * 0.45
    sy2 = cy + math.sin(ang2) * streak_r * 0.45
    d.ellipse([*P(sx2 - 0.03, sy2 - 0.03), *P(sx2 + 0.03, sy2 + 0.03)],
              fill=(255, 220, 255, 180))

    # ---- label (center disc) ----
    label_r = R * 0.28
    # label outline
    d.ellipse([*P(cx - label_r - 0.008, cy - label_r - 0.008),
               *P(cx + label_r + 0.008, cy + label_r + 0.008)],
              fill=(20, 10, 30, 255))
    # label fill (amber)
    d.ellipse([*P(cx - label_r, cy - label_r), *P(cx + label_r, cy + label_r)],
              fill=(230, 160, 40, 255))
    # label highlight (upper-left)
    d.ellipse([*P(cx - label_r * 0.55, cy - label_r * 0.55),
               *P(cx - label_r * 0.05, cy - label_r * 0.15)],
              fill=(255, 220, 120, 200))
    # label shade (lower-right)
    d.ellipse([*P(cx + label_r * 0.15, cy + label_r * 0.15),
               *P(cx + label_r * 0.65, cy + label_r * 0.65)],
              fill=(160, 100, 20, 180))

    # ---- center spindle hole ----
    hole_r = R * 0.045
    d.ellipse([*P(cx - hole_r, cy - hole_r), *P(cx + hole_r, cy + hole_r)],
              fill=(10, 6, 20, 255))
    d.ellipse([*P(cx - hole_r * 0.5, cy - hole_r * 0.5),
               *P(cx + hole_r * 0.5, cy + hole_r * 0.5)],
              fill=(40, 20, 60, 255))

    # ---- tonearm (sways slightly) ----
    # pivot point at upper-right of record
    px = cx + R * 0.72
    py = cy - R * 0.62
    # arm direction: sway changes angle
    base_ang = math.pi * 0.55 + sway * 0.18
    arm_len = R * 0.55
    ax = px + math.cos(base_ang) * arm_len
    ay = py + math.sin(base_ang) * arm_len

    # tonearm outline (dark)
    d.line([P(px, py), P(ax, ay)], fill=(10, 6, 20, 255), width=int(S * 0.022), joint="curve")
    # tonearm base fill (cyan)
    d.line([P(px, py), P(ax, ay)], fill=(80, 220, 240, 255), width=int(S * 0.014), joint="curve")
    # tonearm highlight
    d.line([P(px - 0.008, py - 0.008), P(ax - 0.008, ay - 0.008)],
           fill=(200, 255, 255, 200), width=int(S * 0.006), joint="curve")

    # pivot joint (ellipse)
    d.ellipse([*P(px - 0.035, py - 0.035), *P(px + 0.035, py + 0.035)],
              fill=(10, 6, 20, 255))
    d.ellipse([*P(px - 0.025, py - 0.025), *P(px + 0.025, py + 0.025)],
              fill=(80, 220, 240, 255))
    d.ellipse([*P(px - 0.015, py - 0.015), *P(px + 0.015, py + 0.015)],
              fill=(200, 255, 255, 200))

    # stylus head at arm tip
    d.ellipse([*P(ax - 0.028, ay - 0.028), *P(ax + 0.028, ay + 0.028)],
              fill=(10, 6, 20, 255))
    d.ellipse([*P(ax - 0.018, ay - 0.018), *P(ax + 0.018, ay + 0.018)],
              fill=(230, 160, 40, 255))
    d.ellipse([*P(ax - 0.010, ay - 0.010), *P(ax + 0.010, ay + 0.010)],
              fill=(255, 220, 120, 200))

    # ---- sparkles (periodic) ----
    for i in range(4):
        phase = 2.0 * math.pi * (t + i * 0.25)
        sp_x = cx + math.cos(phase) * R * 1.05
        sp_y = cy + math.sin(phase) * R * 1.05
        # keep within margin
        sp_x = max(0.10, min(0.90, sp_x))
        sp_y = max(0.10, min(0.90, sp_y))
        sr = 0.012 + 0.008 * math.sin(phase * 2.0)
        d.ellipse([*P(sp_x - sr, sp_y - sr), *P(sp_x + sr, sp_y + sr)],
                  fill=(255, 240, 180, 220))

    return img.resize((CELL, CELL), Image.LANCZOS)
