import math
import random
from PIL import Image, ImageDraw

TITLE = "Mirror disco ball"
TAGS = ["disco", "mirror", "vj", "loop"]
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
    sway = math.sin(2 * math.pi * t)          # chain sway
    spin = math.cos(2 * math.pi * 2 * t)      # ball rotation
    bob = math.sin(2 * math.pi * 3 * t)       # vertical bob
    pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 4 * t)

    cx = 0.5 + 0.035 * sway
    cy = 0.52 + 0.045 * bob

    # ---- chain ----
    chain_top = (0.5, 0.10)
    chain_bot = (cx, cy - 0.20)
    # dark outline
    d.line([P(*chain_top), P(*chain_bot)], fill=(20, 30, 40, 255), width=int(0.022 * S))
    # base
    d.line([P(*chain_top), P(*chain_bot)], fill=(120, 140, 160, 255), width=int(0.014 * S))
    # highlight
    d.line([P(chain_top[0] - 0.006, chain_top[1]), P(chain_bot[0] - 0.006, chain_bot[1])],
           fill=(220, 235, 255, 255), width=int(0.005 * S))
    # chain links (small ellipses along the chain)
    for i in range(6):
        u = i / 5.0
        lx = chain_top[0] + (chain_bot[0] - chain_top[0]) * u
        ly = chain_top[1] + (chain_bot[1] - chain_top[1]) * u
        r = 0.012
        d.ellipse([*P(lx - r, ly - r), *P(lx + r, ly + r)], fill=(60, 80, 100, 255))
        d.ellipse([*P(lx - r * 0.6, ly - r * 0.6), *P(lx + r * 0.2, ly + r * 0.2)],
                  fill=(200, 220, 240, 255))

    # ---- ball body ----
    R = 0.20
    # dark outline (larger copy)
    d.ellipse([*P(cx - R - 0.012, cy - R - 0.012), *P(cx + R + 0.012, cy + R + 0.012)],
              fill=(10, 20, 30, 255))
    # base fill (deep cyan)
    d.ellipse([*P(cx - R, cy - R), *P(cx + R, cy + R)], fill=(30, 120, 150, 255))

    # facet grid: rows and columns of small quads on the sphere
    rows = 6
    cols = 8
    for i in range(rows):
        for j in range(cols):
            # spherical-ish mapping
            v = (i + 0.5) / rows * 2 - 1
            u = (j + 0.5) / cols * 2 - 1
            # rotate grid with spin
            ang = spin * 0.6
            uu = u * math.cos(ang) - v * math.sin(ang)
            vv = u * math.sin(ang) + v * math.cos(ang)
            # only keep facets inside the sphere silhouette
            if uu * uu + vv * vv > 0.95:
                continue
            fx = cx + uu * R * 0.85
            fy = cy + vv * R * 0.85
            fw = R * 0.16
            fh = R * 0.14
            # facet colour depends on position and pulse
            base_hue = (uu + vv) * 0.5
            if base_hue > 0.2:
                col = (180, 240, 255, 255)
            elif base_hue < -0.2:
                col = (20, 80, 110, 255)
            else:
                col = (80, 200, 220, 255)
            # facet outline
            d.rectangle([*P(fx - fw - 0.006, fy - fh - 0.006),
                         *P(fx + fw + 0.006, fy + fh + 0.006)],
                        fill=(10, 20, 30, 255))
            d.rectangle([*P(fx - fw, fy - fh), *P(fx + fw, fy + fh)], fill=col)
            # facet highlight
            d.rectangle([*P(fx - fw * 0.5, fy - fh * 0.5),
                         *P(fx + fw * 0.1, fy + fh * 0.1)],
                        fill=(255, 255, 255, int(180 * pulse)))

    # big highlight on upper-left of ball
    d.ellipse([*P(cx - R * 0.55, cy - R * 0.55), *P(cx - R * 0.15, cy - R * 0.15)],
              fill=(255, 255, 255, int(200 * pulse)))
    # darker shade on lower-right
    d.ellipse([*P(cx + R * 0.25, cy + R * 0.25), *P(cx + R * 0.75, cy + R * 0.75)],
              fill=(10, 40, 60, 180))

    # ---- light flecks around the ball ----
    flecks = [
        (cx - R - 0.06, cy - R * 0.4),
        (cx + R + 0.05, cy - R * 0.2),
        (cx - R * 0.3, cy + R + 0.07),
        (cx + R * 0.4, cy + R + 0.06),
        (cx - R * 0.6, cy - R * 0.7),
    ]
    for k, (fx, fy) in enumerate(flecks):
        phase = math.sin(2 * math.pi * (3 * t + k * 0.5))
        size = 0.018 + 0.012 * (phase * 0.5 + 0.5)
        alpha = int(120 + 100 * (phase * 0.5 + 0.5))
        # glow
        d.ellipse([*P(fx - size * 1.6, fy - size * 1.6),
                   *P(fx + size * 1.6, fy + size * 1.6)],
                  fill=(255, 240, 180, alpha // 3))
        # core
        d.ellipse([*P(fx - size, fy - size), *P(fx + size, fy + size)],
                  fill=(255, 255, 220, alpha))

    # ---- sparkle stars (periodic) ----
    for k in range(4):
        ang = 2 * math.pi * (t + k * 0.25)
        sx = cx + 0.28 * math.cos(ang)
        sy = cy + 0.28 * math.sin(ang)
        s = 0.012 + 0.008 * (math.sin(2 * math.pi * (4 * t + k)) * 0.5 + 0.5)
        d.line([P(sx - s, sy), P(sx + s, sy)], fill=(255, 255, 255, 220), width=int(0.006 * S))
        d.line([P(sx, sy - s), P(sx, sy + s)], fill=(255, 255, 255, 220), width=int(0.006 * S))

    return img.resize((CELL, CELL), Image.LANCZOS)
