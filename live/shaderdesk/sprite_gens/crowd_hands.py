import math
import random
from PIL import Image, ImageDraw

TITLE = "Crowd wave silhouettes"
TAGS = ["crowd", "silhouette", "wave", "vj", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

_rng = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def P(x, y):
        return (x * S, y * S)

    def poly(pts, fill):
        d.polygon([P(x, y) for x, y in pts], fill=fill)

    def ell(cx, cy, rx, ry, fill):
        d.ellipse([*P(cx - rx, cy - ry), *P(cx + rx, cy + ry)], fill=fill)

    def line(pts, fill, w):
        d.line([P(x, y) for x, y in pts], fill=fill, width=int(w * S), joint="curve")

    # palette
    CYAN = (40, 220, 255)
    CYAN_D = (10, 60, 90)
    CYAN_H = (180, 250, 255)
    MAG = (255, 60, 200)
    MAG_D = (80, 10, 60)
    MAG_H = (255, 180, 230)
    AMB = (255, 190, 60)
    AMB_D = (90, 50, 10)
    AMB_H = (255, 230, 160)
    LIME = (140, 255, 90)
    LIME_D = (40, 90, 20)
    LIME_H = (210, 255, 170)
    WHITE = (255, 255, 255)

    # global bob
    bob = math.sin(2 * math.pi * t) * 0.02

    # crowd of 7 figures across the bottom
    n = 7
    base_x = [0.14 + i * (0.72 / (n - 1)) for i in range(n)]
    hues = [CYAN, MAG, AMB, LIME, CYAN, MAG, AMB]
    dark = [CYAN_D, MAG_D, AMB_D, LIME_D, CYAN_D, MAG_D, AMB_D]
    high = [CYAN_H, MAG_H, AMB_H, LIME_H, CYAN_H, MAG_H, AMB_H]

    for i in range(n):
        cx = base_x[i]
        # wave phase per figure
        phase = 2 * math.pi * t + i * (2 * math.pi / n)
        wave = math.sin(phase)
        bob_i = bob + 0.015 * math.sin(phase * 1.0)

        # body base y
        body_y = 0.78 + bob_i

        # torso (shoulders) - dark outline then fill
        tw = 0.075
        th = 0.14
        torso_pts = [
            (cx - tw, body_y),
            (cx - tw * 0.9, body_y - th),
            (cx + tw * 0.9, body_y - th),
            (cx + tw, body_y),
        ]
        poly(torso_pts, dark[i])
        poly([
            (cx - tw * 0.85, body_y - 0.005),
            (cx - tw * 0.75, body_y - th * 0.9),
            (cx + tw * 0.75, body_y - th * 0.9),
            (cx + tw * 0.85, body_y - 0.005),
        ], hues[i])
        # highlight stripe
        poly([
            (cx - tw * 0.55, body_y - th * 0.85),
            (cx - tw * 0.35, body_y - th * 0.85),
            (cx - tw * 0.25, body_y - th * 0.15),
            (cx - tw * 0.45, body_y - th * 0.15),
        ], high[i])

        # neck
        ell(cx, body_y - th - 0.01, 0.022, 0.02, dark[i])
        ell(cx, body_y - th - 0.01, 0.018, 0.016, hues[i])

        # head
        head_y = body_y - th - 0.075 + bob_i * 0.5
        hr = 0.055
        ell(cx, head_y, hr + 0.008, hr + 0.008, dark[i])
        ell(cx, head_y, hr, hr, hues[i])
        # visor / face highlight
        ell(cx - 0.012, head_y - 0.012, 0.022, 0.018, high[i])
        # eye dot
        ell(cx + 0.018, head_y - 0.005, 0.008, 0.008, WHITE)

        # arms raised waving
        # shoulder points
        sx_l = cx - tw * 0.85
        sy_l = body_y - th * 0.85
        sx_r = cx + tw * 0.85
        sy_r = body_y - th * 0.85

        # left arm angle: raised up-left, waving
        a_l = -math.pi * 0.55 + wave * 0.35
        # right arm angle: raised up-right, opposite wave
        a_r = -math.pi * 0.45 - wave * 0.35

        upper_len = 0.09
        lower_len = 0.085

        # left upper
        ex_l = sx_l + math.cos(a_l) * upper_len
        ey_l = sy_l + math.sin(a_l) * upper_len
        line([(sx_l, sy_l), (ex_l, ey_l)], dark[i], 0.035)
        line([(sx_l, sy_l), (ex_l, ey_l)], hues[i], 0.028)

        # left lower
        a2_l = a_l + 0.5 + wave * 0.25
        hx_l = ex_l + math.cos(a2_l) * lower_len
        hy_l = ey_l + math.sin(a2_l) * lower_len
        line([(ex_l, ey_l), (hx_l, hy_l)], dark[i], 0.032)
        line([(ex_l, ey_l), (hx_l, hy_l)], hues[i], 0.026)

        # left hand
        ell(hx_l, hy_l, 0.022, 0.022, dark[i])
        ell(hx_l, hy_l, 0.018, 0.018, high[i])

        # right upper
        ex_r = sx_r + math.cos(a_r) * upper_len
        ey_r = sy_r + math.sin(a_r) * upper_len
        line([(sx_r, sy_r), (ex_r, ey_r)], dark[i], 0.035)
        line([(sx_r, sy_r), (ex_r, ey_r)], hues[i], 0.028)

        # right lower
        a2_r = a_r - 0.5 - wave * 0.25
        hx_r = ex_r + math.cos(a2_r) * lower_len
        hy_r = ey_r + math.sin(a2_r) * lower_len
        line([(ex_r, ey_r), (hx_r, hy_r)], dark[i], 0.032)
        line([(ex_r, ey_r), (hx_r, hy_r)], hues[i], 0.026)

        # right hand
        ell(hx_r, hy_r, 0.022, 0.022, dark[i])
        ell(hx_r, hy_r, 0.018, 0.018, high[i])

        # phone-like light in some hands
        if i % 2 == 0:
            px = hx_l
            py = hy_l - 0.02
            ell(px, py, 0.016, 0.022, AMB_D)
            ell(px, py, 0.012, 0.018, AMB)
            ell(px - 0.004, py - 0.006, 0.006, 0.008, WHITE)

    # sparkles / small lights floating above crowd
    for k in range(6):
        ph = 2 * math.pi * t + k * (2 * math.pi / 6)
        sx = 0.18 + (k / 5) * 0.64
        sy = 0.42 + 0.06 * math.sin(ph)
        r = 0.012 + 0.006 * math.sin(ph * 2)
        col = [CYAN, MAG, AMB, LIME, WHITE, CYAN][k]
        ell(sx, sy, r + 0.004, r + 0.004, (10, 10, 20))
        ell(sx, sy, r, r, col)
        ell(sx - r * 0.3, sy - r * 0.3, r * 0.4, r * 0.4, WHITE)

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
