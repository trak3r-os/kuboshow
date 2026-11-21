import math
import random
from PIL import Image, ImageDraw

TITLE = "Video call grid"
TAGS = ["vj", "sprite", "video-call", "grid", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def _rounded_rect(d, x0, y0, x1, y1, r, fill):
    d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    P = lambda x, y: (x * S, y * S)

    # Palette
    CYAN = (40, 220, 255)
    CYAN_DARK = (10, 80, 110)
    CYAN_LIGHT = (170, 250, 255)
    MAGENTA = (255, 60, 200)
    MAGENTA_DARK = (110, 20, 90)
    MAGENTA_LIGHT = (255, 180, 240)
    AMBER = (255, 190, 60)
    AMBER_DARK = (120, 70, 20)
    AMBER_LIGHT = (255, 230, 150)
    LIME = (140, 255, 90)
    LIME_DARK = (50, 110, 30)
    LIME_LIGHT = (210, 255, 170)
    WHITE = (250, 250, 250)

    # Tile layout: 2x2 grid inside central area
    tile_w = 0.34
    tile_h = 0.34
    gap = 0.06
    cx0 = 0.5 - tile_w - gap / 2
    cx1 = 0.5 + gap / 2
    cy0 = 0.5 - tile_h - gap / 2
    cy1 = 0.5 + gap / 2

    tiles = [
        (cx0, cy0, CYAN, CYAN_DARK, CYAN_LIGHT, 0.0),
        (cx1, cy0, MAGENTA, MAGENTA_DARK, MAGENTA_LIGHT, 0.25),
        (cx0, cy1, AMBER, AMBER_DARK, AMBER_LIGHT, 0.5),
        (cx1, cy1, LIME, LIME_DARK, LIME_LIGHT, 0.75),
    ]

    # Glow border cycles on tile index 1 (magenta)
    glow_phase = math.sin(2 * math.pi * t)
    glow_strength = 0.5 + 0.5 * glow_phase

    for i, (tx, ty, base, dark, light, phase) in enumerate(tiles):
        # Tile border
        bx0 = tx - tile_w / 2
        by0 = ty - tile_h / 2
        bx1 = tx + tile_w / 2
        by1 = ty + tile_h / 2

        # Outer dark outline
        _rounded_rect(d, *P(bx0 - 0.012, by0 - 0.012), *P(bx1 + 0.012, by1 + 0.012), 0.05 * S, dark)
        # Tile fill
        _rounded_rect(d, *P(bx0, by0), *P(bx1, by1), 0.045 * S, (20, 20, 30, 255))

        # Glow border on tile 1
        if i == 1:
            glow_r = 0.012 + 0.008 * glow_strength
            _rounded_rect(d, *P(bx0 - glow_r, by0 - glow_r), *P(bx1 + glow_r, by1 + glow_r), 0.05 * S,
                          (255, 100, 220, int(180 * glow_strength)))

        # Head-and-shoulders silhouette inside tile
        # Nod/wave phase
        nod = math.sin(2 * math.pi * t + phase * 2 * math.pi)
        wave = math.cos(2 * math.pi * t + phase * 2 * math.pi)

        # Head center
        hx = tx
        hy = ty - 0.06 + 0.025 * nod
        hr = 0.075

        # Shoulders / torso
        torso_top = hy + hr * 0.8
        torso_bottom = by1 - 0.03
        torso_w = 0.16

        # Torso polygon
        torso_pts = [
            P(hx - torso_w * 0.5, torso_top),
            P(hx + torso_w * 0.5, torso_top),
            P(hx + torso_w * 0.65, torso_bottom),
            P(hx - torso_w * 0.65, torso_bottom),
        ]
        # Dark outline
        outline_pts = [
            P(hx - torso_w * 0.55, torso_top - 0.01),
            P(hx + torso_w * 0.55, torso_top - 0.01),
            P(hx + torso_w * 0.7, torso_bottom + 0.01),
            P(hx - torso_w * 0.7, torso_bottom + 0.01),
        ]
        d.polygon(outline_pts, fill=dark)
        d.polygon(torso_pts, fill=base)

        # Torso highlight (upper-left)
        hl_pts = [
            P(hx - torso_w * 0.35, torso_top + 0.02),
            P(hx - torso_w * 0.1, torso_top + 0.02),
            P(hx - torso_w * 0.15, torso_bottom - 0.02),
            P(hx - torso_w * 0.45, torso_bottom - 0.02),
        ]
        d.polygon(hl_pts, fill=light)

        # Torso shade (lower-right)
        sh_pts = [
            P(hx + torso_w * 0.15, torso_top + 0.02),
            P(hx + torso_w * 0.45, torso_top + 0.02),
            P(hx + torso_w * 0.55, torso_bottom - 0.02),
            P(hx + torso_w * 0.25, torso_bottom - 0.02),
        ]
        d.polygon(sh_pts, fill=dark)

        # Belt stripe
        belt_y = torso_top + (torso_bottom - torso_top) * 0.55
        d.line([P(hx - torso_w * 0.55, belt_y), P(hx + torso_w * 0.55, belt_y)],
               fill=WHITE, width=int(0.012 * S))

        # Head dark outline
        d.ellipse([*P(hx - hr - 0.012, hy - hr - 0.012), *P(hx + hr + 0.012, hy + hr + 0.012)], fill=dark)
        # Head base
        d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], fill=base)
        # Head highlight
        d.ellipse([*P(hx - hr * 0.6, hy - hr * 0.7), *P(hx - hr * 0.1, hy - hr * 0.2)], fill=light)

        # Face details: visor / eyes
        eye_y = hy - 0.01
        d.ellipse([*P(hx - 0.03, eye_y - 0.012), *P(hx - 0.015, eye_y + 0.012)], fill=WHITE)
        d.ellipse([*P(hx + 0.015, eye_y - 0.012), *P(hx + 0.03, eye_y + 0.012)], fill=WHITE)

        # Mouth
        mouth_y = hy + 0.025
        d.line([P(hx - 0.02, mouth_y), P(hx + 0.02, mouth_y)], fill=WHITE, width=int(0.008 * S))

        # Hair / cap
        cap_pts = [
            P(hx - hr * 0.9, hy - hr * 0.6),
            P(hx + hr * 0.9, hy - hr * 0.6),
            P(hx + hr * 0.7, hy - hr * 1.1),
            P(hx - hr * 0.7, hy - hr * 1.1),
        ]
        d.polygon(cap_pts, fill=dark)
        cap_inner = [
            P(hx - hr * 0.75, hy - hr * 0.65),
            P(hx + hr * 0.75, hy - hr * 0.65),
            P(hx + hr * 0.55, hy - hr * 1.0),
            P(hx - hr * 0.55, hy - hr * 1.0),
        ]
        d.polygon(cap_inner, fill=base)

        # Arms: one waving
        # Left arm (static-ish)
        la_x = hx - torso_w * 0.55
        la_y = torso_top + 0.02
        la_angle = math.sin(2 * math.pi * t + phase * 2 * math.pi) * 0.3
        la_len = 0.09
        la_end_x = la_x - la_len * math.cos(la_angle)
        la_end_y = la_y + la_len * math.sin(la_angle)
        d.line([P(la_x, la_y), P(la_end_x, la_end_y)], fill=dark, width=int(0.022 * S), joint="curve")
        d.line([P(la_x, la_y), P(la_end_x, la_end_y)], fill=base, width=int(0.016 * S), joint="curve")
        d.ellipse([*P(la_end_x - 0.018, la_end_y - 0.018), *P(la_end_x + 0.018, la_end_y + 0.018)], fill=dark)
        d.ellipse([*P(la_end_x - 0.014, la_end_y - 0.014), *P(la_end_x + 0.014, la_end_y + 0.014)], fill=base)

        # Right arm (waving)
        ra_x = hx + torso_w * 0.55
        ra_y = torso_top + 0.02
        ra_angle = -0.4 + wave * 0.5
        ra_len = 0.1
        ra_end_x = ra_x + ra_len * math.cos(ra_angle)
        ra_end_y = ra_y - ra_len * math.sin(ra_angle)
        d.line([P(ra_x, ra_y), P(ra_end_x, ra_end_y)], fill=dark, width=int(0.022 * S), joint="curve")
        d.line([P(ra_x, ra_y), P(ra_end_x, ra_end_y)], fill=base, width=int(0.016 * S), joint="curve")
        d.ellipse([*P(ra_end_x - 0.018, ra_end_y - 0.018), *P(ra_end_x + 0.018, ra_end_y + 0.018)], fill=dark)
        d.ellipse([*P(ra_end_x - 0.014, ra_end_y - 0.014), *P(ra_end_x + 0.014, ra_end_y + 0.014)], fill=base)

    # Sparkles around the grid (periodic)
    for k in range(6):
        angle = 2 * math.pi * t + k * math.pi / 3
        sx = 0.5 + 0.38 * math.cos(angle)
        sy = 0.5 + 0.38 * math.sin(angle)
        sr = 0.008 + 0.006 * abs(math.sin(2 * math.pi * t + k))
        d.ellipse([*P(sx - sr, sy - sr), *P(sx + sr, sy + sr)], fill=(255, 255, 255, 200))

    return img.resize((CELL, CELL), Image.LANCZOS)


# --- margin wrapper: keep the artwork clear of the cell edges ---
_draw_inner = draw
_MARGIN_SCALE = 0.86


def draw(t):
    from PIL import Image as _Im
    img = _draw_inner(t)
    n = max(1, int(round(img.width * _MARGIN_SCALE)))
    small = img.resize((n, n), _Im.LANCZOS)
    out = _Im.new("RGBA", img.size, (0, 0, 0, 0))
    o = (img.width - n) // 2
    out.paste(small, (o, o))
    return out
