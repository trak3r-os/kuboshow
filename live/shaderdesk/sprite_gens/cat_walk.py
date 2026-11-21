import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon cat walk cycle"
TAGS = ["cat", "walk", "neon", "sprite", "loop"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def P(x, y):
        return (x * S, y * S)

    # ---------- palette ----------
    CYAN = (60, 220, 255)
    CYAN_DARK = (10, 60, 90)
    CYAN_LIGHT = (180, 245, 255)
    MAGENTA = (255, 70, 200)
    MAGENTA_DARK = (110, 20, 80)
    MAGENTA_LIGHT = (255, 180, 230)
    AMBER = (255, 190, 60)
    AMBER_DARK = (120, 70, 10)
    AMBER_LIGHT = (255, 230, 150)
    LIME = (140, 255, 120)
    LIME_DARK = (40, 100, 30)
    LIME_LIGHT = (210, 255, 190)
    WHITE = (255, 255, 255)

    # ---------- periodic motion ----------
    phase = math.sin(2 * math.pi * t)          # body bob
    bob = 0.035 * phase
    walk = math.sin(2 * math.pi * t)           # leg swing
    walk2 = math.sin(2 * math.pi * t + math.pi)
    tail_wave = math.sin(2 * math.pi * 2 * t)
    tail_wave2 = math.cos(2 * math.pi * 2 * t)
    head_tilt = 0.05 * math.sin(2 * math.pi * t + 0.6)

    # ---------- body anchor ----------
    bx = 0.50
    by = 0.55 + bob

    # ---------- helper: draw a thick limb with outline/fill/highlight ----------
    def limb(p0, p1, p2, width, fill, dark, light):
        # outline
        d.line([P(*p0), P(*p1), P(*p2)], fill=dark + (255,), width=width + 6, joint="curve")
        # base
        d.line([P(*p0), P(*p1), P(*p2)], fill=fill + (255,), width=width, joint="curve")
        # highlight along upper-left side
        d.line([P(*p0), P(*p1), P(*p2)], fill=light + (255,), width=max(2, width // 3), joint="curve")

    def joint(p, r, fill, dark, light):
        d.ellipse([*P(p[0] - r - 0.012, p[1] - r - 0.012), *P(p[0] + r + 0.012, p[1] + r + 0.012)], fill=dark + (255,))
        d.ellipse([*P(p[0] - r, p[1] - r), *P(p[0] + r, p[1] + r)], fill=fill + (255,))
        d.ellipse([*P(p[0] - r * 0.55, p[1] - r * 0.65), *P(p[0] - r * 0.05, p[1] - r * 0.15)], fill=light + (255,))

    # ---------- TAIL (curling sine motion) ----------
    tail_base = (bx - 0.22, by + 0.02)
    tail_mid = (
        bx - 0.34 + 0.05 * tail_wave,
        by - 0.10 + 0.06 * tail_wave2,
    )
    tail_tip = (
        bx - 0.40 + 0.08 * tail_wave2,
        by - 0.24 + 0.10 * tail_wave,
    )
    # outline
    d.line([P(*tail_base), P(*tail_mid), P(*tail_tip)], fill=MAGENTA_DARK + (255,), width=22, joint="curve")
    # base
    d.line([P(*tail_base), P(*tail_mid), P(*tail_tip)], fill=MAGENTA + (255,), width=16, joint="curve")
    # highlight
    d.line([P(*tail_base), P(*tail_mid), P(*tail_tip)], fill=MAGENTA_LIGHT + (255,), width=6, joint="curve")
    # tail tip puff
    d.ellipse([*P(tail_tip[0] - 0.05, tail_tip[1] - 0.05), *P(tail_tip[0] + 0.05, tail_tip[1] + 0.05)], fill=MAGENTA_DARK + (255,))
    d.ellipse([*P(tail_tip[0] - 0.04, tail_tip[1] - 0.04), *P(tail_tip[0] + 0.04, tail_tip[1] + 0.04)], fill=MAGENTA_LIGHT + (255,))

    # ---------- BACK LEG (further from viewer) ----------
    back_hip = (bx - 0.10, by + 0.12)
    back_knee = (bx - 0.14 + 0.05 * walk2, by + 0.24)
    back_foot = (bx - 0.16 + 0.08 * walk2, by + 0.34)
    limb(back_hip, back_knee, back_foot, 14, CYAN_DARK, CYAN_DARK, CYAN_LIGHT)
    joint(back_knee, 0.035, CYAN_DARK, CYAN_DARK, CYAN_LIGHT)
    # back paw
    d.ellipse([*P(back_foot[0] - 0.055, back_foot[1] - 0.03), *P(back_foot[0] + 0.055, back_foot[1] + 0.035)], fill=CYAN_DARK + (255,))
    d.ellipse([*P(back_foot[0] - 0.045, back_foot[1] - 0.025), *P(back_foot[0] + 0.045, back_foot[1] + 0.025)], fill=CYAN + (255,))

    # ---------- FRONT LEG (nearer viewer) ----------
    front_hip = (bx + 0.10, by + 0.12)
    front_knee = (bx + 0.14 + 0.05 * walk, by + 0.24)
    front_foot = (bx + 0.16 + 0.08 * walk, by + 0.34)
    limb(front_hip, front_knee, front_foot, 16, CYAN, CYAN_DARK, CYAN_LIGHT)
    joint(front_knee, 0.04, CYAN, CYAN_DARK, CYAN_LIGHT)
    # front paw
    d.ellipse([*P(front_foot[0] - 0.06, front_foot[1] - 0.035), *P(front_foot[0] + 0.06, front_foot[1] + 0.04)], fill=CYAN_DARK + (255,))
    d.ellipse([*P(front_foot[0] - 0.05, front_foot[1] - 0.03), *P(front_foot[0] + 0.05, front_foot[1] + 0.03)], fill=CYAN_LIGHT + (255,))

    # ---------- TORSO ----------
    torso = [
        P(bx - 0.20, by - 0.10),
        P(bx + 0.20, by - 0.10),
        P(bx + 0.22, by + 0.14),
        P(bx - 0.22, by + 0.14),
    ]
    # outline
    d.polygon([
        P(bx - 0.23, by - 0.13),
        P(bx + 0.23, by - 0.13),
        P(bx + 0.25, by + 0.17),
        P(bx - 0.25, by + 0.17),
    ], fill=CYAN_DARK + (255,))
    # base
    d.polygon(torso, fill=CYAN + (255,))
    # highlight (upper-left)
    d.polygon([
        P(bx - 0.18, by - 0.08),
        P(bx - 0.02, by - 0.08),
        P(bx - 0.04, by + 0.10),
        P(bx - 0.18, by + 0.10),
    ], fill=CYAN_LIGHT + (255,))
    # shade (lower-right)
    d.polygon([
        P(bx + 0.08, by - 0.06),
        P(bx + 0.20, by - 0.06),
        P(bx + 0.22, by + 0.12),
        P(bx + 0.10, by + 0.12),
    ], fill=CYAN_DARK + (255,))

    # belt stripe
    d.polygon([
        P(bx - 0.22, by + 0.06),
        P(bx + 0.22, by + 0.06),
        P(bx + 0.22, by + 0.10),
        P(bx - 0.22, by + 0.10),
    ], fill=AMBER_DARK + (255,))
    d.polygon([
        P(bx - 0.20, by + 0.07),
        P(bx + 0.20, by + 0.07),
        P(bx + 0.20, by + 0.09),
        P(bx - 0.20, by + 0.09),
    ], fill=AMBER + (255,))

    # ---------- HEAD ----------
    hx = bx + 0.22
    hy = by - 0.20 + head_tilt
    hr = 0.14
    # outline
    d.ellipse([*P(hx - hr - 0.015, hy - hr - 0.015), *P(hx + hr + 0.015, hy + hr + 0.015)], fill=CYAN_DARK + (255,))
    # base
    d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], fill=CYAN + (255,))
    # highlight
    d.ellipse([*P(hx - hr * 0.75, hy - hr * 0.75), *P(hx - hr * 0.15, hy - hr * 0.15)], fill=CYAN_LIGHT + (255,))
    # shade
    d.ellipse([*P(hx + hr * 0.25, hy + hr * 0.25), *P(hx + hr * 0.85, hy + hr * 0.85)], fill=CYAN_DARK + (255,))

    # ears (triangles)
    ear1 = [P(hx - 0.06, hy - hr + 0.02), P(hx - 0.02, hy - hr - 0.10), P(hx + 0.04, hy - hr + 0.02)]
    ear2 = [P(hx + 0.06, hy - hr + 0.02), P(hx + 0.10, hy - hr - 0.10), P(hx + 0.14, hy - hr + 0.02)]
    for ear in (ear1, ear2):
        d.polygon(ear, fill=CYAN_DARK + (255,))
    # inner ears
    d.polygon([P(hx - 0.04, hy - hr + 0.01), P(hx - 0.02, hy - hr - 0.06), P(hx + 0.02, hy - hr + 0.01)], fill=MAGENTA + (255,))
    d.polygon([P(hx + 0.08, hy - hr + 0.01), P(hx + 0.10, hy - hr - 0.06), P(hx + 0.12, hy - hr + 0.01)], fill=MAGENTA + (255,))

    # face: eyes
    d.ellipse([*P(hx - 0.05, hy - 0.03), *P(hx - 0.01, hy + 0.01)], fill=WHITE + (255,))
    d.ellipse([*P(hx + 0.05, hy - 0.03), *P(hx + 0.09, hy + 0.01)], fill=WHITE + (255,))
    d.ellipse([*P(hx - 0.04, hy - 0.02), *P(hx - 0.02, hy + 0.00)], fill=(20, 20, 30, 255))
    d.ellipse([*P(hx + 0.06, hy - 0.02), *P(hx + 0.08, hy + 0.00)], fill=(20, 20, 30, 255))

    # nose
    d.polygon([P(hx - 0.02, hy + 0.05), P(hx + 0.02, hy + 0.05), P(hx, hy + 0.08)], fill=MAGENTA_DARK + (255,))
    d.polygon([P(hx - 0.015, hy + 0.055), P(hx + 0.015, hy + 0.055), P(hx, hy + 0.075)], fill=MAGENTA_LIGHT + (255,))

    # whiskers
    d.line([P(hx - 0.04, hy + 0.06), P(hx - 0.14, hy + 0.04)], fill=WHITE + (255,), width=2)
    d.line([P(hx - 0.04, hy + 0.08), P(hx - 0.14, hy + 0.10)], fill=WHITE + (255,), width=2)
    d.line([P(hx + 0.04, hy + 0.06), P(hx + 0.14, hy + 0.04)], fill=WHITE + (255,), width=2)
    d.line([P(hx + 0.04, hy + 0.08), P(hx + 0.14, hy + 0.10)], fill=WHITE + (255,), width=2)

    # ---------- SPARKLES (periodic) ----------
    for i in range(3):
        ang = 2 * math.pi * (t + i / 3.0)
        sx = bx + 0.30 + 0.06 * math.cos(ang)
        sy = by - 0.30 + 0.06 * math.sin(ang)
        r = 0.018 + 0.008 * math.sin(2 * math.pi * t + i)
        d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=AMBER_LIGHT + (255,))
        d.ellipse([*P(sx - r * 0.5, sy - r * 0.5), *P(sx + r * 0.5, sy + r * 0.5)], fill=WHITE + (255,))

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
