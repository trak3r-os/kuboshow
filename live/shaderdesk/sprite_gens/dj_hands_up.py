import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon DJ pumping"
TAGS = ["dj", "music", "neon", "character", "loop"]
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

    # periodic quantities
    bob = math.sin(2 * math.pi * t)              # body bounce
    pumpL = math.sin(2 * math.pi * t)            # left arm pump
    pumpR = math.sin(2 * math.pi * t + math.pi)  # right arm pump (opposite phase)
    sway = math.cos(2 * math.pi * t)             # slight body sway
    head_tilt = math.sin(2 * math.pi * t + 0.6)  # head bob

    # palette
    CYAN = (60, 230, 255)
    CYAN_DARK = (10, 60, 80)
    CYAN_HI = (200, 255, 255)
    MAG = (255, 70, 200)
    MAG_DARK = (90, 20, 70)
    MAG_HI = (255, 180, 230)
    AMBER = (255, 190, 60)
    AMBER_DARK = (110, 60, 10)
    AMBER_HI = (255, 240, 180)
    LIME = (140, 255, 90)
    LIME_DARK = (40, 100, 30)
    WHITE = (255, 255, 255)

    # ---- geometry helpers ----
    def outline_ellipse(cx, cy, rx, ry, fill):
        d.ellipse([*P(cx - rx - 0.012, cy - ry - 0.012),
                   *P(cx + rx + 0.012, cy + ry + 0.012)], fill=fill)

    def outline_poly(pts, fill):
        # expand polygon slightly by drawing a thicker outline first
        d.line(pts + [pts[0]], fill=fill, width=int(0.028 * S), joint="curve")

    def limb(x0, y0, x1, y1, x2, y2, w, col_dark, col_base, col_hi):
        # dark outline
        d.line([P(x0, y0), P(x1, y1)], fill=col_dark, width=int(w * S + 0.03 * S), joint="curve")
        d.line([P(x1, y1), P(x2, y2)], fill=col_dark, width=int(w * S + 0.03 * S), joint="curve")
        # base
        d.line([P(x0, y0), P(x1, y1)], fill=col_base, width=int(w * S), joint="curve")
        d.line([P(x1, y1), P(x2, y2)], fill=col_base, width=int(w * S), joint="curve")
        # highlight along upper-left edge
        d.line([P(x0 - 0.008, y0 - 0.008), P(x1 - 0.008, y1 - 0.008)],
               fill=col_hi, width=int(w * S * 0.35), joint="curve")
        d.line([P(x1 - 0.008, y1 - 0.008), P(x2 - 0.008, y2 - 0.008)],
               fill=col_hi, width=int(w * S * 0.35), joint="curve")
        # joints
        for (jx, jy) in [(x1, y1), (x2, y2)]:
            outline_ellipse(jx, jy, w * 0.55, w * 0.55, col_dark)
            d.ellipse([*P(jx - w * 0.5, jy - w * 0.5), *P(jx + w * 0.5, jy + w * 0.5)],
                      fill=col_base)
            d.ellipse([*P(jx - w * 0.25, jy - w * 0.35), *P(jx + w * 0.05, jy - w * 0.05)],
                      fill=col_hi)

    # ---- body center ----
    cx = 0.5 + 0.02 * sway
    cy_body = 0.58 + 0.03 * bob

    # ---- torso (polygon) ----
    torso_pts = [
        P(cx - 0.13, cy_body - 0.16),
        P(cx + 0.13, cy_body - 0.16),
        P(cx + 0.16, cy_body + 0.10),
        P(cx - 0.16, cy_body + 0.10),
    ]
    outline_poly(torso_pts, MAG_DARK)
    d.polygon(torso_pts, fill=MAG)
    # highlight on upper-left
    hi_pts = [
        P(cx - 0.10, cy_body - 0.14),
        P(cx + 0.02, cy_body - 0.14),
        P(cx + 0.04, cy_body + 0.02),
        P(cx - 0.10, cy_body + 0.02),
    ]
    d.polygon(hi_pts, fill=MAG_HI)
    # belt stripe
    belt = [
        P(cx - 0.16, cy_body + 0.04),
        P(cx + 0.16, cy_body + 0.04),
        P(cx + 0.16, cy_body + 0.08),
        P(cx - 0.16, cy_body + 0.08),
    ]
    d.polygon(belt, fill=AMBER_DARK)
    d.polygon([P(cx - 0.15, cy_body + 0.045), P(cx + 0.15, cy_body + 0.045),
               P(cx + 0.15, cy_body + 0.065), P(cx - 0.15, cy_body + 0.065)], fill=AMBER)

    # ---- neck ----
    d.line([P(cx - 0.05, cy_body - 0.16), P(cx + 0.05, cy_body - 0.16)],
           fill=CYAN_DARK, width=int(0.06 * S), joint="curve")
    d.line([P(cx - 0.04, cy_body - 0.16), P(cx + 0.04, cy_body - 0.16)],
           fill=CYAN, width=int(0.045 * S), joint="curve")

    # ---- headphones around neck ----
    hp_y = cy_body - 0.10
    d.arc([*P(cx - 0.14, hp_y - 0.06), *P(cx + 0.14, hp_y + 0.10)],
          start=200, end=340, fill=CYAN_DARK, width=int(0.035 * S))
    d.arc([*P(cx - 0.13, hp_y - 0.05), *P(cx + 0.13, hp_y + 0.09)],
          start=200, end=340, fill=CYAN, width=int(0.025 * S))
    # ear cups
    for ex in (cx - 0.14, cx + 0.14):
        outline_ellipse(ex, hp_y + 0.02, 0.045, 0.055, CYAN_DARK)
        d.ellipse([*P(ex - 0.038, hp_y - 0.033), *P(ex + 0.038, hp_y + 0.073)], fill=CYAN)
        d.ellipse([*P(ex - 0.022, hp_y - 0.020), *P(ex + 0.010, hp_y + 0.020)], fill=CYAN_HI)

    # ---- head ----
    hx = cx + 0.02 * head_tilt
    hy = cy_body - 0.28 + 0.015 * bob
    hr = 0.13
    outline_ellipse(hx, hy, hr, hr, CYAN_DARK)
    d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], fill=CYAN)
    # highlight
    d.ellipse([*P(hx - hr * 0.7, hy - hr * 0.75), *P(hx - hr * 0.1, hy - hr * 0.25)],
              fill=CYAN_HI)
    # visor / sunglasses
    d.polygon([P(hx - 0.10, hy - 0.02), P(hx + 0.10, hy - 0.02),
               P(hx + 0.09, hy + 0.05), P(hx - 0.09, hy + 0.05)], fill=MAG_DARK)
    d.polygon([P(hx - 0.085, hy - 0.015), P(hx + 0.085, hy - 0.015),
               P(hx + 0.075, hy + 0.035), P(hx - 0.075, hy + 0.035)], fill=MAG)
    d.polygon([P(hx - 0.06, hy - 0.010), P(hx - 0.02, hy - 0.010),
               P(hx - 0.02, hy + 0.020), P(hx - 0.06, hy + 0.020)], fill=MAG_HI)
    # mouth
    d.line([P(hx - 0.04, hy + 0.075), P(hx + 0.04, hy + 0.075)],
           fill=CYAN_DARK, width=int(0.012 * S), joint="curve")
    # hair tuft (secondary motion)
    tuft_sway = math.sin(2 * math.pi * t + 1.2) * 0.02
    d.polygon([P(hx - 0.06, hy - hr + 0.01),
               P(hx + 0.02 + tuft_sway, hy - hr - 0.05),
               P(hx + 0.08, hy - hr + 0.02)], fill=LIME_DARK)
    d.polygon([P(hx - 0.04, hy - hr + 0.01),
               P(hx + 0.02 + tuft_sway, hy - hr - 0.035),
               P(hx + 0.06, hy - hr + 0.02)], fill=LIME)

    # ---- arms (raised, pumping) ----
    # shoulders
    shL = (cx - 0.14, cy_body - 0.14)
    shR = (cx + 0.14, cy_body - 0.14)

    # left arm: upper goes up-left, lower pumps up/down
    aL = pumpL * 0.35
    elbowL = (shL[0] - 0.16, shL[1] - 0.18 + aL * 0.10)
    handL = (elbowL[0] - 0.10 + aL * 0.06, elbowL[1] - 0.20 - aL * 0.12)
    limb(shL[0], shL[1], elbowL[0], elbowL[1], handL[0], handL[1],
         0.045, CYAN_DARK, CYAN, CYAN_HI)
    # hand
    outline_ellipse(handL[0], handL[1], 0.055, 0.055, CYAN_DARK)
    d.ellipse([*P(handL[0] - 0.045, handL[1] - 0.045), *P(handL[0] + 0.045, handL[1] + 0.045)],
              fill=CYAN)
    d.ellipse([*P(handL[0] - 0.030, handL[1] - 0.030), *P(handL[0] - 0.005, handL[1] - 0.005)],
              fill=CYAN_HI)

    # right arm: upper goes up-right, lower pumps opposite
    aR = pumpR * 0.35
    elbowR = (shR[0] + 0.16, shR[1] - 0.18 + aR * 0.10)
    handR = (elbowR[0] + 0.10 - aR * 0.06, elbowR[1] - 0.20 - aR * 0.12)
    limb(shR[0], shR[1], elbowR[0], elbowR[1], handR[0], handR[1],
         0.045, CYAN_DARK, CYAN, CYAN_HI)
    outline_ellipse(handR[0], handR[1], 0.055, 0.055, CYAN_DARK)
    d.ellipse([*P(handR[0] - 0.045, handR[1] - 0.045), *P(handR[0] + 0.045, handR[1] + 0.045)],
              fill=CYAN)
    d.ellipse([*P(handR[0] - 0.030, handR[1] - 0.030), *P(handR[0] - 0.005, handR[1] - 0.005)],
              fill=CYAN_HI)

    # ---- legs (slight bounce) ----
    hipL = (cx - 0.07, cy_body + 0.10)
    hipR = (cx + 0.07, cy_body + 0.10)
    kneeL = (hipL[0] - 0.02, hipL[1] + 0.14)
    footL = (kneeL[0] - 0.02, kneeL[1] + 0.14)
    kneeR = (hipR[0] + 0.02, hipR[1] + 0.14)
    footR = (kneeR[0] + 0.02, kneeR[1] + 0.14)
    limb(hipL[0], hipL[1], kneeL[0], kneeL[1], footL[0], footL[1],
         0.05, MAG_DARK, MAG, MAG_HI)
    limb(hipR[0], hipR[1], kneeR[0], kneeR[1], footR[0], footR[1],
         0.05, MAG_DARK, MAG, MAG_HI)
    # shoes
    for (fx, fy) in [(footL[0], footL[1]), (footR[0], footR[1])]:
        outline_ellipse(fx, fy + 0.02, 0.075, 0.045, AMBER_DARK)
        d.ellipse([*P(fx - 0.065, fy - 0.020), *P(fx + 0.065, fy + 0.060)], fill=AMBER)
        d.ellipse([*P(fx - 0.050, fy - 0.010), *P(fx - 0.010, fy + 0.020)], fill=AMBER_HI)

    # ---- sparkles (periodic) ----
    for i in range(4):
        ang = 2 * math.pi * t + i * math.pi / 2
        sx = cx + 0.28 * math.cos(ang)
        sy = cy_body - 0.30 + 0.18 * math.sin(ang)
        if 0.08 < sx < 0.92 and 0.08 < sy < 0.92:
            r = 0.018 + 0.008 * math.sin(2 * math.pi * t + i)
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
