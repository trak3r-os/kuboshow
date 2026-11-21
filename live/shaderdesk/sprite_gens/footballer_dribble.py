import math
import random
from PIL import Image, ImageDraw

TITLE = "Dribbling football player"
TAGS = ["sports", "soccer", "run-cycle", "neon", "silhouette"]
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

    # ---- palette ----
    OUTLINE = (10, 14, 30, 255)
    CYAN = (60, 220, 255, 255)
    CYAN_HI = (170, 245, 255, 255)
    CYAN_LO = (20, 130, 180, 255)
    MAG = (255, 70, 200, 255)
    MAG_HI = (255, 170, 230, 255)
    MAG_LO = (170, 30, 130, 255)
    AMBER = (255, 190, 60, 255)
    AMBER_HI = (255, 230, 150, 255)
    AMBER_LO = (200, 120, 20, 255)
    LIME = (140, 255, 90, 255)
    LIME_HI = (200, 255, 160, 255)
    LIME_LO = (80, 180, 40, 255)
    WHITE = (245, 250, 255, 255)

    # ---- periodic motion ----
    ph = math.sin(2 * math.pi * t)          # main phase
    ph2 = math.sin(2 * math.pi * t + math.pi)  # opposite phase
    bob = 0.035 * math.sin(2 * math.pi * 2 * t)
    lean = 0.04 * math.sin(2 * math.pi * t)

    # ---- body anchor ----
    hip_x = 0.50 + lean
    hip_y = 0.62 + bob

    # ---- legs (forward kinematics) ----
    def leg(phase, side):
        # thigh angle from vertical
        a1 = 0.55 * math.sin(2 * math.pi * t + phase) + 0.15
        a2 = 0.55 * math.sin(2 * math.pi * t + phase + 0.9) - 0.15
        thigh_len = 0.17
        shin_len = 0.17
        kx = hip_x + side * 0.02 + thigh_len * math.sin(a1)
        ky = hip_y + thigh_len * math.cos(a1)
        fx = kx + shin_len * math.sin(a2)
        fy = ky + shin_len * math.cos(a2)
        return (hip_x, hip_y), (kx, ky), (fx, fy)

    legA = leg(0.0, -1)
    legB = leg(math.pi, 1)

    # ---- draw order: back leg first ----
    def draw_leg(pts, shoe_col, shoe_hi):
        hip, knee, foot = pts
        # outline
        d.line([P(*hip), P(*knee)], fill=OUTLINE, width=int(0.075 * S), joint="curve")
        d.line([P(*knee), P(*foot)], fill=OUTLINE, width=int(0.065 * S), joint="curve")
        # base
        d.line([P(*hip), P(*knee)], fill=MAG, width=int(0.055 * S), joint="curve")
        d.line([P(*knee), P(*foot)], fill=MAG_LO, width=int(0.048 * S), joint="curve")
        # highlight
        d.line([P(hip[0] - 0.012, hip[1] + 0.01), P(knee[0] - 0.012, knee[1])],
               fill=MAG_HI, width=int(0.018 * S), joint="curve")
        # knee joint
        d.ellipse([*P(knee[0] - 0.028, knee[1] - 0.028), *P(knee[0] + 0.028, knee[1] + 0.028)],
                  fill=MAG)
        d.ellipse([*P(knee[0] - 0.018, knee[1] - 0.022), *P(knee[0] + 0.005, knee[1] - 0.005)],
                  fill=MAG_HI)
        # shoe
        sx, sy = foot
        d.ellipse([*P(sx - 0.055, sy - 0.025), *P(sx + 0.055, sy + 0.035)], fill=OUTLINE)
        d.ellipse([*P(sx - 0.048, sy - 0.020), *P(sx + 0.048, sy + 0.030)], fill=shoe_col)
        d.ellipse([*P(sx - 0.035, sy - 0.018), *P(sx + 0.010, sy - 0.002)], fill=shoe_hi)

    draw_leg(legB, CYAN, CYAN_HI)
    draw_leg(legA, CYAN, CYAN_HI)

    # ---- torso ----
    torso = [
        P(hip_x - 0.10, hip_y - 0.02),
        P(hip_x + 0.10, hip_y - 0.02),
        P(hip_x + 0.13, hip_y - 0.30),
        P(hip_x - 0.13, hip_y - 0.30),
    ]
    d.polygon(torso, fill=OUTLINE)
    torso_in = [
        P(hip_x - 0.085, hip_y - 0.03),
        P(hip_x + 0.085, hip_y - 0.03),
        P(hip_x + 0.115, hip_y - 0.28),
        P(hip_x - 0.115, hip_y - 0.28),
    ]
    d.polygon(torso_in, fill=LIME)
    # highlight on upper-left
    d.polygon([
        P(hip_x - 0.075, hip_y - 0.05),
        P(hip_x - 0.02, hip_y - 0.05),
        P(hip_x - 0.03, hip_y - 0.27),
        P(hip_x - 0.10, hip_y - 0.27),
    ], fill=LIME_HI)
    # shade on right
    d.polygon([
        P(hip_x + 0.05, hip_y - 0.05),
        P(hip_x + 0.085, hip_y - 0.05),
        P(hip_x + 0.11, hip_y - 0.27),
        P(hip_x + 0.06, hip_y - 0.27),
    ], fill=LIME_LO)
    # belt stripe
    d.polygon([
        P(hip_x - 0.10, hip_y - 0.10),
        P(hip_x + 0.10, hip_y - 0.10),
        P(hip_x + 0.105, hip_y - 0.14),
        P(hip_x - 0.105, hip_y - 0.14),
    ], fill=AMBER)
    d.polygon([
        P(hip_x - 0.09, hip_y - 0.11),
        P(hip_x + 0.05, hip_y - 0.11),
        P(hip_x + 0.05, hip_y - 0.13),
        P(hip_x - 0.09, hip_y - 0.13),
    ], fill=AMBER_HI)

    # ---- arms ----
    def arm(phase, side):
        a1 = 0.7 * math.sin(2 * math.pi * t + phase) + 0.2
        a2 = 0.6 * math.sin(2 * math.pi * t + phase + 1.1) - 0.3
        shoulder = (hip_x + side * 0.11, hip_y - 0.26)
        upper = 0.14
        lower = 0.14
        ex = shoulder[0] + side * upper * math.sin(a1)
        ey = shoulder[1] + upper * math.cos(a1)
        hx = ex + side * lower * math.sin(a2)
        hy = ey + lower * math.cos(a2)
        return shoulder, (ex, ey), (hx, hy)

    armA = arm(0.0, -1)
    armB = arm(math.pi, 1)

    def draw_arm(pts):
        sh, el, hand = pts
        d.line([P(*sh), P(*el)], fill=OUTLINE, width=int(0.065 * S), joint="curve")
        d.line([P(*el), P(*hand)], fill=OUTLINE, width=int(0.055 * S), joint="curve")
        d.line([P(*sh), P(*el)], fill=CYAN, width=int(0.048 * S), joint="curve")
        d.line([P(*el), P(*hand)], fill=CYAN_LO, width=int(0.042 * S), joint="curve")
        d.line([P(sh[0] - 0.01, sh[1] + 0.01), P(el[0] - 0.01, el[1])],
               fill=CYAN_HI, width=int(0.016 * S), joint="curve")
        d.ellipse([*P(el[0] - 0.022, el[1] - 0.022), *P(el[0] + 0.022, el[1] + 0.022)], fill=CYAN)
        d.ellipse([*P(hand[0] - 0.030, hand[1] - 0.030), *P(hand[0] + 0.030, hand[1] + 0.030)], fill=OUTLINE)
        d.ellipse([*P(hand[0] - 0.024, hand[1] - 0.024), *P(hand[0] + 0.024, hand[1] + 0.024)], fill=WHITE)
        d.ellipse([*P(hand[0] - 0.018, hand[1] - 0.020), *P(hand[0] + 0.005, hand[1] - 0.005)], fill=(255, 255, 255, 255))

    draw_arm(armB)
    draw_arm(armA)

    # ---- head ----
    head_x = hip_x + 0.02
    head_y = hip_y - 0.40 + 0.012 * math.sin(2 * math.pi * t)
    hr = 0.105
    d.ellipse([*P(head_x - hr, head_y - hr), *P(head_x + hr, head_y + hr)], fill=OUTLINE)
    d.ellipse([*P(head_x - hr + 0.008, head_y - hr + 0.008),
               *P(head_x + hr - 0.008, head_y + hr - 0.008)], fill=AMBER)
    # highlight
    d.ellipse([*P(head_x - hr * 0.75, head_y - hr * 0.75),
               *P(head_x - hr * 0.15, head_y - hr * 0.15)], fill=AMBER_HI)
    # shade
    d.ellipse([*P(head_x + hr * 0.35, head_y + hr * 0.25),
               *P(head_x + hr * 0.85, head_y + hr * 0.75)], fill=AMBER_LO)
    # hair / cap
    d.polygon([
        P(head_x - hr, head_y - hr * 0.55),
        P(head_x - hr * 0.9, head_y - hr * 1.05),
        P(head_x + hr * 0.6, head_y - hr * 1.05),
        P(head_x + hr, head_y - hr * 0.55),
    ], fill=OUTLINE)
    d.polygon([
        P(head_x - hr * 0.85, head_y - hr * 0.55),
        P(head_x - hr * 0.75, head_y - hr * 0.95),
        P(head_x + hr * 0.5, head_y - hr * 0.95),
        P(head_x + hr * 0.85, head_y - hr * 0.55),
    ], fill=MAG)
    d.polygon([
        P(head_x - hr * 0.75, head_y - hr * 0.60),
        P(head_x - hr * 0.65, head_y - hr * 0.90),
        P(head_x - hr * 0.15, head_y - hr * 0.90),
        P(head_x - hr * 0.20, head_y - hr * 0.60),
    ], fill=MAG_HI)
    # visor / eye
    d.ellipse([*P(head_x + 0.035, head_y - 0.045), *P(head_x + 0.075, head_y - 0.015)], fill=OUTLINE)
    d.ellipse([*P(head_x + 0.040, head_y - 0.040), *P(head_x + 0.070, head_y - 0.020)], fill=CYAN)
    d.ellipse([*P(head_x + 0.045, head_y - 0.038), *P(head_x + 0.055, head_y - 0.028)], fill=WHITE)
    # mouth
    d.line([P(head_x + 0.02, head_y + 0.045), P(head_x + 0.06, head_y + 0.045)],
           fill=OUTLINE, width=int(0.012 * S), joint="curve")

    # ---- football ----
    ball_phase = math.sin(2 * math.pi * t)
    ball_x = 0.50 + 0.10 * math.sin(2 * math.pi * t + 0.4)
    ball_y = 0.80 - 0.06 * abs(math.sin(2 * math.pi * t))
    br = 0.075
    # shadow
    d.ellipse([*P(ball_x - br * 1.1, ball_y + br * 0.55),
               *P(ball_x + br * 1.1, ball_y + br * 0.85)], fill=(0, 0, 0, 60))
    # outline
    d.ellipse([*P(ball_x - br, ball_y - br), *P(ball_x + br, ball_y + br)], fill=OUTLINE)
    # base
    d.ellipse([*P(ball_x - br + 0.006, ball_y - br + 0.006),
               *P(ball_x + br - 0.006, ball_y + br - 0.006)], fill=WHITE)
    # highlight
    d.ellipse([*P(ball_x - br * 0.65, ball_y - br * 0.65),
               *P(ball_x - br * 0.15, ball_y - br * 0.15)], fill=(255, 255, 255, 255))
    # pentagon patches
    for i in range(5):
        ang = 2 * math.pi * i / 5 + 0.3
        px = ball_x + br * 0.55 * math.cos(ang)
        py = ball_y + br * 0.55 * math.sin(ang)
        d.ellipse([*P(px - 0.018, py - 0.018), *P(px + 0.018, py + 0.018)], fill=OUTLINE)
    # center patch
    d.ellipse([*P(ball_x - 0.022, ball_y - 0.022), *P(ball_x + 0.022, ball_y + 0.022)], fill=OUTLINE)

    # ---- sparkles (periodic) ----
    for i in range(4):
        sp = math.sin(2 * math.pi * t + i * 1.7)
        sx = 0.18 + 0.10 * (i % 2) + 0.06 * sp
        sy = 0.22 + 0.12 * (i // 2) + 0.05 * math.cos(2 * math.pi * t + i)
        r = 0.012 + 0.008 * abs(sp)
        d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=(255, 255, 255, 180))
        d.ellipse([*P(sx - r * 0.5, sy - r * 0.5), *P(sx + r * 0.5, sy + r * 0.5)],
                  fill=(200, 255, 255, 220))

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
