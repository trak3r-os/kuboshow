import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon singer with mic"
TAGS = ["singer", "microphone", "music", "neon", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    P = lambda x, y: (x * S, y * S)

    # ---------- palette ----------
    CYAN = (60, 220, 255)
    CYAN_DARK = (10, 60, 90)
    CYAN_HI = (180, 250, 255)
    MAG = (255, 70, 200)
    MAG_DARK = (80, 10, 60)
    MAG_HI = (255, 180, 230)
    AMBER = (255, 190, 60)
    AMBER_DARK = (90, 50, 10)
    AMBER_HI = (255, 240, 160)
    LIME = (140, 255, 120)
    LIME_DARK = (30, 80, 20)
    LIME_HI = (220, 255, 200)
    WHITE = (255, 255, 255)

    # ---------- periodic motion ----------
    bob = math.sin(2 * math.pi * t) * 0.02
    head_tilt = math.sin(2 * math.pi * t + 0.6) * 0.10
    sway = math.sin(2 * math.pi * t + 1.2) * 0.03

    cx = 0.50 + sway
    cy = 0.62 + bob

    # ---------- helpers ----------
    def shape_ellipse(x, y, rx, ry, fill, dark, hi):
        d.ellipse([*P(x - rx - 0.012, y - ry - 0.012),
                   *P(x + rx + 0.012, y + ry + 0.012)], fill=dark)
        d.ellipse([*P(x - rx, y - ry), *P(x + rx, y + ry)], fill=fill)
        d.ellipse([*P(x - rx * 0.55, y - ry * 0.65),
                   *P(x - rx * 0.05, y - ry * 0.15)], fill=hi)

    def shape_poly(pts, fill, dark, hi_pts):
        d.polygon([(x + (0.012 if x < 0.5 else -0.012), y + (0.012 if y < 0.5 else -0.012))
                   for (x, y) in pts], fill=dark)
        d.polygon(pts, fill=fill)
        d.polygon(hi_pts, fill=hi_pts[0] if False else fill)  # placeholder replaced below
        # actual highlight drawn separately by caller

    def limb(x0, y0, x1, y1, x2, y2, w, fill, dark):
        d.line([P(x0, y0), P(x1, y1)], fill=dark, width=int(w * S + 6), joint="curve")
        d.line([P(x1, y1), P(x2, y2)], fill=dark, width=int(w * S + 6), joint="curve")
        d.line([P(x0, y0), P(x1, y1)], fill=fill, width=int(w * S), joint="curve")
        d.line([P(x1, y1), P(x2, y2)], fill=fill, width=int(w * S), joint="curve")
        d.ellipse([*P(x1 - w * 0.6, y1 - w * 0.6), *P(x1 + w * 0.6, y1 + w * 0.6)], fill=fill)
        d.ellipse([*P(x2 - w * 0.55, y2 - w * 0.55), *P(x2 + w * 0.55, y2 + w * 0.55)], fill=fill)

    # ---------- mic stand ----------
    stand_x = cx + 0.16
    stand_top = cy - 0.10
    stand_bot = 0.90
    d.line([P(stand_x, stand_top), P(stand_x, stand_bot)], fill=(40, 40, 60, 255), width=int(0.018 * S))
    d.line([P(stand_x - 0.06, stand_bot), P(stand_x + 0.06, stand_bot)], fill=(40, 40, 60, 255), width=int(0.018 * S))
    mic_y = stand_top - 0.02
    shape_ellipse(stand_x, mic_y, 0.045, 0.055, MAG, MAG_DARK, MAG_HI)
    for i in range(3):
        yy = mic_y - 0.03 + i * 0.02
        d.line([P(stand_x - 0.03, yy), P(stand_x + 0.03, yy)], fill=MAG_DARK, width=int(0.006 * S))

    # ---------- legs ----------
    leg_swing = math.sin(2 * math.pi * t) * 0.04
    limb(cx - 0.06, cy + 0.18, cx - 0.10 + leg_swing, cy + 0.32,
         cx - 0.12 + leg_swing, cy + 0.44, 0.035, CYAN_DARK, CYAN_DARK)
    limb(cx + 0.06, cy + 0.18, cx + 0.10 - leg_swing, cy + 0.32,
         cx + 0.12 - leg_swing, cy + 0.44, 0.035, CYAN_DARK, CYAN_DARK)
    shape_ellipse(cx - 0.12 + leg_swing, cy + 0.45, 0.055, 0.030, AMBER, AMBER_DARK, AMBER_HI)
    shape_ellipse(cx + 0.12 - leg_swing, cy + 0.45, 0.055, 0.030, AMBER, AMBER_DARK, AMBER_HI)

    # ---------- torso ----------
    torso_pts = [
        (cx - 0.14, cy - 0.10),
        (cx + 0.14, cy - 0.10),
        (cx + 0.16, cy + 0.18),
        (cx - 0.16, cy + 0.18),
    ]
    d.polygon([(x + (0.012 if x < 0.5 else -0.012), y + (0.012 if y < 0.5 else -0.012))
               for (x, y) in torso_pts], fill=MAG_DARK)
    d.polygon(torso_pts, fill=MAG)
    torso_hi = [
        (cx - 0.12, cy - 0.08),
        (cx - 0.02, cy - 0.08),
        (cx - 0.04, cy + 0.14),
        (cx - 0.12, cy + 0.14),
    ]
    d.polygon(torso_hi, fill=MAG_HI)

    # belt
    d.polygon([P(cx - 0.16, cy + 0.10), P(cx + 0.16, cy + 0.10),
               P(cx + 0.16, cy + 0.14), P(cx - 0.16, cy + 0.14)], fill=LIME)
    d.polygon([P(cx - 0.16, cy + 0.10), P(cx - 0.06, cy + 0.10),
               P(cx - 0.06, cy + 0.14), P(cx - 0.16, cy + 0.14)], fill=LIME_HI)

    # ---------- neck ----------
    d.line([P(cx - 0.03, cy - 0.10), P(cx + 0.03, cy - 0.10)], fill=CYAN_DARK, width=int(0.05 * S))
    d.line([P(cx - 0.02, cy - 0.10), P(cx + 0.02, cy - 0.10)], fill=CYAN, width=int(0.035 * S))

    # ---------- head ----------
    hx = cx + head_tilt * 0.5
    hy = cy - 0.22 + bob * 0.5
    hr = 0.10
    shape_ellipse(hx, hy, hr, hr * 1.05, CYAN, CYAN_DARK, CYAN_HI)

    # hair / cap
    d.polygon([
        P(hx - hr * 0.95, hy - hr * 0.55),
        P(hx - hr * 0.75, hy - hr * 1.15),
        P(hx + hr * 0.75, hy - hr * 1.15),
        P(hx + hr * 0.95, hy - hr * 0.55),
    ], fill=AMBER_DARK)
    d.polygon([
        P(hx - hr * 0.85, hy - hr * 0.60),
        P(hx - hr * 0.65, hy - hr * 1.05),
        P(hx + hr * 0.65, hy - hr * 1.05),
        P(hx + hr * 0.85, hy - hr * 0.60),
    ], fill=AMBER)
    d.polygon([
        P(hx - hr * 0.70, hy - hr * 0.75),
        P(hx - hr * 0.55, hy - hr * 1.00),
        P(hx - hr * 0.20, hy - hr * 1.00),
        P(hx - hr * 0.35, hy - hr * 0.75),
    ], fill=AMBER_HI)

    # visor / eyes
    d.ellipse([*P(hx - hr * 0.55, hy - hr * 0.15), *P(hx + hr * 0.55, hy + hr * 0.10)], fill=(20, 20, 40))
    d.ellipse([*P(hx - hr * 0.45, hy - hr * 0.05), *P(hx - hr * 0.15, hy + hr * 0.05)], fill=WHITE)
    d.ellipse([*P(hx + hr * 0.15, hy - hr * 0.05), *P(hx + hr * 0.45, hy + hr * 0.05)], fill=WHITE)
    d.ellipse([*P(hx - hr * 0.20, hy + hr * 0.30), *P(hx + hr * 0.20, hy + hr * 0.42)], fill=MAG_DARK)

    # ---------- arms ----------
    la_swing = math.sin(2 * math.pi * t + 0.4) * 0.03
    limb(cx - 0.14, cy - 0.06,
         cx - 0.20 + la_swing, cy + 0.02,
         stand_x - 0.02, mic_y + 0.06, 0.035, CYAN, CYAN_DARK)
    shape_ellipse(stand_x - 0.02, mic_y + 0.06, 0.035, 0.030, CYAN_HI, CYAN_DARK, WHITE)

    ra_phase = math.sin(2 * math.pi * t + 1.8)
    ra_x1 = cx + 0.20 + ra_phase * 0.06
    ra_y1 = cy - 0.02 - ra_phase * 0.04
    ra_x2 = cx + 0.30 + ra_phase * 0.10
    ra_y2 = cy - 0.20 - ra_phase * 0.08
    limb(cx + 0.14, cy - 0.06, ra_x1, ra_y1, ra_x2, ra_y2, 0.035, CYAN, CYAN_DARK)
    shape_ellipse(ra_x2, ra_y2, 0.035, 0.030, CYAN_HI, CYAN_DARK, WHITE)

    # ---------- music notes ----------
    for i in range(4):
        phase = 2 * math.pi * t + i * (math.pi / 2)
        nx = cx + 0.18 + math.sin(phase) * 0.10
        ny = cy - 0.30 - (i * 0.06) - math.sin(phase) * 0.04
        d.line([P(nx, ny), P(nx, ny - 0.05)], fill=AMBER, width=int(0.010 * S))
        d.ellipse([*P(nx - 0.025, ny - 0.02), *P(nx + 0.025, ny + 0.02)], fill=AMBER)
        d.ellipse([*P(nx - 0.015, ny - 0.015), *P(nx + 0.005, ny - 0.005)], fill=AMBER_HI)

    # ---------- sparkles ----------
    for i in range(5):
        phase = 2 * math.pi * t + i * (math.pi / 2.5)
        sx = cx - 0.25 + math.cos(phase) * 0.08
        sy = cy - 0.15 + math.sin(phase) * 0.10
        r = 0.012 + 0.006 * math.sin(phase * 2)
        d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=WHITE)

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
