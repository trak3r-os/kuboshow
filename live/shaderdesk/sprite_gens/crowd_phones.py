import math
import random
from PIL import Image, ImageDraw

TITLE = "Crowd with glowing phones"
TAGS = ["crowd", "concert", "phones", "silhouette", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def _poly(d, pts, fill):
    d.polygon([tuple(p) for p in pts], fill=fill)


def _ellipse(d, cx, cy, rx, ry, fill):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill)


def _line(d, a, b, w, fill):
    d.line([tuple(a), tuple(b)], fill=fill, width=int(w), joint="curve")


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic quantities
    sway = math.sin(2 * math.pi * t)          # global sway
    bob1 = math.sin(2 * math.pi * t + 0.0)
    bob2 = math.sin(2 * math.pi * t + 2.1)
    bob3 = math.sin(2 * math.pi * t + 4.2)
    phone_rot = math.sin(2 * math.pi * t + 1.0)

    # palette
    CYAN = (40, 220, 255)
    CYAN_DARK = (10, 60, 80)
    CYAN_HI = (180, 250, 255)
    MAG = (255, 60, 200)
    MAG_DARK = (80, 10, 60)
    MAG_HI = (255, 180, 230)
    AMB = (255, 190, 60)
    AMB_DARK = (90, 50, 10)
    AMB_HI = (255, 240, 180)
    LIME = (120, 255, 120)
    LIME_DARK = (30, 80, 30)
    LIME_HI = (200, 255, 200)
    WHITE = (255, 255, 255)

    def figure(cx, base_y, bob, sway_amt, hue_main, hue_dark, hue_hi,
               phone_hue, phone_dark, phone_hi, lean):
        # body bob
        by = base_y + bob * 0.035
        # torso (shoulders seen from behind)
        tw = 0.16
        th = 0.24
        torso_pts = [
            P(cx - tw, by - th),
            P(cx + tw, by - th),
            P(cx + tw * 0.85, by),
            P(cx - tw * 0.85, by),
        ]
        # outline
        _poly(d, torso_pts, hue_dark)
        # base fill
        _poly(d, torso_pts, hue_main)
        # highlight (upper-left)
        hi_pts = [
            P(cx - tw * 0.85, by - th * 0.9),
            P(cx - tw * 0.3, by - th * 0.9),
            P(cx - tw * 0.25, by - th * 0.2),
            P(cx - tw * 0.75, by - th * 0.2),
        ]
        _poly(d, hi_pts, hue_hi)
        # belt stripe
        _line(d, P(cx - tw * 0.85, by - th * 0.35),
              P(cx + tw * 0.85, by - th * 0.35), S * 0.018, hue_dark)

        # neck
        _ellipse(d, P(cx, by - th - 0.02)[0], P(cx, by - th - 0.02)[1],
                 S * 0.035, S * 0.03, hue_dark)

        # head (rounded)
        hx = cx + lean * 0.02
        hy = by - th - 0.09
        hr = 0.075
        _ellipse(d, P(hx, hy)[0], P(hx, hy)[1], S * hr, S * hr * 1.05, hue_dark)
        _ellipse(d, P(hx, hy)[0], P(hx, hy)[1], S * hr * 0.92, S * hr * 0.98, hue_main)
        # hair cap
        _ellipse(d, P(hx - 0.01, hy - 0.03)[0], P(hx - 0.01, hy - 0.03)[1],
                 S * hr * 0.85, S * hr * 0.55, hue_dark)
        # highlight on head
        _ellipse(d, P(hx - 0.03, hy - 0.02)[0], P(hx - 0.03, hy - 0.02)[1],
                 S * hr * 0.35, S * hr * 0.35, hue_hi)

        # arms raised holding phone
        # shoulder points
        sx_l = cx - tw * 0.9
        sx_r = cx + tw * 0.9
        sy = by - th + 0.02

        # left arm (upper + lower)
        ua = math.sin(2 * math.pi * t + 0.5) * 0.25
        la = math.sin(2 * math.pi * t + 1.2) * 0.2
        elbow_l = (sx_l - 0.05, sy - 0.10 + ua)
        hand_l = (elbow_l[0] - 0.04, elbow_l[1] - 0.12 + la)
        _line(d, P(sx_l, sy), P(elbow_l[0], elbow_l[1]), S * 0.045, hue_dark)
        _line(d, P(elbow_l[0], elbow_l[1]), P(hand_l[0], hand_l[1]), S * 0.04, hue_dark)
        _line(d, P(sx_l, sy), P(elbow_l[0], elbow_l[1]), S * 0.03, hue_main)
        _line(d, P(elbow_l[0], elbow_l[1]), P(hand_l[0], hand_l[1]), S * 0.028, hue_main)
        _ellipse(d, P(elbow_l[0], elbow_l[1])[0], P(elbow_l[0], elbow_l[1])[1],
                 S * 0.025, S * 0.025, hue_hi)

        # right arm
        ua2 = math.sin(2 * math.pi * t + 2.5) * 0.25
        la2 = math.sin(2 * math.pi * t + 3.0) * 0.2
        elbow_r = (sx_r + 0.05, sy - 0.10 + ua2)
        hand_r = (elbow_r[0] + 0.04, elbow_r[1] - 0.12 + la2)
        _line(d, P(sx_r, sy), P(elbow_r[0], elbow_r[1]), S * 0.045, hue_dark)
        _line(d, P(elbow_r[0], elbow_r[1]), P(hand_r[0], hand_r[1]), S * 0.04, hue_dark)
        _line(d, P(sx_r, sy), P(elbow_r[0], elbow_r[1]), S * 0.03, hue_main)
        _line(d, P(elbow_r[0], elbow_r[1]), P(hand_r[0], hand_r[1]), S * 0.028, hue_main)
        _ellipse(d, P(elbow_r[0], elbow_r[1])[0], P(elbow_r[0], elbow_r[1])[1],
                 S * 0.025, S * 0.025, hue_hi)

        # phones (small rectangles with glow)
        def phone(cx_p, cy_p, rot):
            pw = 0.045
            ph = 0.075
            # outline
            _poly(d, [
                P(cx_p - pw, cy_p - ph),
                P(cx_p + pw, cy_p - ph),
                P(cx_p + pw, cy_p + ph),
                P(cx_p - pw, cy_p + ph),
            ], phone_dark)
            # body
            _poly(d, [
                P(cx_p - pw * 0.85, cy_p - ph * 0.85),
                P(cx_p + pw * 0.85, cy_p - ph * 0.85),
                P(cx_p + pw * 0.85, cy_p + ph * 0.85),
                P(cx_p - pw * 0.85, cy_p + ph * 0.85),
            ], phone_hue)
            # screen glow
            _ellipse(d, P(cx_p, cy_p - ph * 0.1)[0], P(cx_p, cy_p - ph * 0.1)[1],
                     S * pw * 0.7, S * ph * 0.6, phone_hi)
            # tiny sparkle
            _ellipse(d, P(cx_p + pw * 0.5, cy_p - ph * 0.5)[0],
                     P(cx_p + pw * 0.5, cy_p - ph * 0.5)[1],
                     S * 0.012, S * 0.012, WHITE)

        phone(hand_l[0], hand_l[1] - 0.02, phone_rot)
        phone(hand_r[0], hand_r[1] - 0.02, -phone_rot)

    # three figures
    figure(0.30 + sway * 0.03, 0.78, bob1, sway, CYAN, CYAN_DARK, CYAN_HI,
           MAG, MAG_DARK, MAG_HI, sway)
    figure(0.50 + sway * 0.02, 0.80, bob2, sway, MAG, MAG_DARK, MAG_HI,
           AMB, AMB_DARK, AMB_HI, -sway)
    figure(0.70 + sway * 0.03, 0.78, bob3, sway, LIME, LIME_DARK, LIME_HI,
           CYAN, CYAN_DARK, CYAN_HI, sway)

    # sparkles around phones (periodic)
    for i in range(6):
        ang = 2 * math.pi * t + i * 1.05
        sx = 0.5 + 0.22 * math.cos(ang)
        sy = 0.55 + 0.18 * math.sin(ang)
        r = 0.008 + 0.004 * math.sin(2 * math.pi * t + i)
        _ellipse(d, P(sx, sy)[0], P(sx, sy)[1], S * r, S * r, WHITE)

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
