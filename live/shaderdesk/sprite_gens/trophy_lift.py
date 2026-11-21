import math
import random
from PIL import Image, ImageDraw

TITLE = "Trophy lift celebration"
TAGS = ["athlete", "trophy", "celebration", "neon", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic quantities
    bob = math.sin(2 * math.pi * t)            # body bounce
    sway = math.sin(2 * math.pi * t + 0.6)     # slight sway
    arm_phase = math.sin(2 * math.pi * t + 1.2)
    trophy_rot = math.sin(2 * math.pi * t)     # slow rotation
    sparkle_phase = 2 * math.pi * t

    # palette
    CYAN = (60, 220, 255)
    CYAN_DARK = (10, 60, 90)
    CYAN_HI = (180, 245, 255)
    MAGENTA = (255, 70, 200)
    MAGENTA_DARK = (90, 20, 70)
    MAGENTA_HI = (255, 180, 230)
    AMBER = (255, 190, 60)
    AMBER_DARK = (120, 70, 10)
    AMBER_HI = (255, 235, 150)
    LIME = (140, 255, 120)
    LIME_DARK = (40, 100, 30)
    LIME_HI = (210, 255, 190)
    WHITE = (255, 255, 255)

    # ---- body geometry ----
    cx = 0.5 + 0.02 * sway
    cy_body = 0.62 + 0.035 * bob

    # torso (polygon)
    torso_top = cy_body - 0.16
    torso_bot = cy_body + 0.14
    tw = 0.13
    torso_pts = [
        P(cx - tw, torso_top),
        P(cx + tw, torso_top),
        P(cx + tw * 1.05, torso_bot),
        P(cx - tw * 1.05, torso_bot),
    ]
    # outline
    d.polygon(torso_pts, fill=MAGENTA_DARK)
    # inner fill slightly smaller
    inner = [
        P(cx - tw * 0.92, torso_top + 0.015),
        P(cx + tw * 0.92, torso_top + 0.015),
        P(cx + tw * 0.95, torso_bot - 0.015),
        P(cx - tw * 0.95, torso_bot - 0.015),
    ]
    d.polygon(inner, fill=MAGENTA)
    # highlight stripe (upper-left)
    d.polygon([
        P(cx - tw * 0.85, torso_top + 0.02),
        P(cx - tw * 0.55, torso_top + 0.02),
        P(cx - tw * 0.5, torso_bot - 0.02),
        P(cx - tw * 0.8, torso_bot - 0.02),
    ], fill=MAGENTA_HI)
    # belt
    belt_y = cy_body + 0.06
    d.polygon([
        P(cx - tw * 1.02, belt_y),
        P(cx + tw * 1.02, belt_y),
        P(cx + tw * 1.02, belt_y + 0.035),
        P(cx - tw * 1.02, belt_y + 0.035),
    ], fill=CYAN_DARK)
    d.polygon([
        P(cx - tw * 0.95, belt_y + 0.005),
        P(cx + tw * 0.95, belt_y + 0.005),
        P(cx + tw * 0.95, belt_y + 0.025),
        P(cx - tw * 0.95, belt_y + 0.025),
    ], fill=CYAN)

    # ---- legs ----
    hip_y = torso_bot
    leg_swing = math.sin(2 * math.pi * t + 0.4) * 0.06

    def draw_leg(side):
        hip_x = cx + side * 0.07
        knee_x = hip_x + side * 0.04 + leg_swing * side
        knee_y = hip_y + 0.14
        foot_x = knee_x + side * 0.02
        foot_y = knee_y + 0.14
        # outline lines
        d.line([P(hip_x, hip_y), P(knee_x, knee_y)], fill=LIME_DARK, width=int(0.055 * S), joint="curve")
        d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=LIME_DARK, width=int(0.05 * S), joint="curve")
        # inner lines
        d.line([P(hip_x, hip_y), P(knee_x, knee_y)], fill=LIME, width=int(0.035 * S), joint="curve")
        d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=LIME, width=int(0.03 * S), joint="curve")
        # knee joint
        kr = 0.035
        d.ellipse([*P(knee_x - kr, knee_y - kr), *P(knee_x + kr, knee_y + kr)], fill=LIME_DARK)
        d.ellipse([*P(knee_x - kr * 0.7, knee_y - kr * 0.7), *P(knee_x + kr * 0.7, knee_y + kr * 0.7)], fill=LIME)
        # shoe
        sr = 0.045
        d.ellipse([*P(foot_x - sr, foot_y - sr * 0.6), *P(foot_x + sr, foot_y + sr * 0.6)], fill=CYAN_DARK)
        d.ellipse([*P(foot_x - sr * 0.8, foot_y - sr * 0.5), *P(foot_x + sr * 0.8, foot_y + sr * 0.5)], fill=CYAN)

    draw_leg(-1)
    draw_leg(1)

    # ---- head ----
    head_y = torso_top - 0.09
    hr = 0.085
    # outline
    d.ellipse([*P(cx - hr, head_y - hr), *P(cx + hr, head_y + hr)], fill=CYAN_DARK)
    d.ellipse([*P(cx - hr * 0.92, head_y - hr * 0.92), *P(cx + hr * 0.92, head_y + hr * 0.92)], fill=CYAN)
    # highlight
    d.ellipse([*P(cx - hr * 0.6, head_y - hr * 0.7), *P(cx - hr * 0.1, head_y - hr * 0.2)], fill=CYAN_HI)
    # visor / face detail
    d.polygon([
        P(cx - hr * 0.55, head_y - hr * 0.05),
        P(cx + hr * 0.55, head_y - hr * 0.05),
        P(cx + hr * 0.45, head_y + hr * 0.25),
        P(cx - hr * 0.45, head_y + hr * 0.25),
    ], fill=MAGENTA_DARK)
    d.polygon([
        P(cx - hr * 0.45, head_y - hr * 0.02),
        P(cx + hr * 0.45, head_y - hr * 0.02),
        P(cx + hr * 0.38, head_y + hr * 0.18),
        P(cx - hr * 0.38, head_y + hr * 0.18),
    ], fill=MAGENTA)
    # eyes
    d.ellipse([*P(cx - hr * 0.25, head_y + 0.02), *P(cx - hr * 0.12, head_y + 0.08)], fill=WHITE)
    d.ellipse([*P(cx + hr * 0.12, head_y + 0.02), *P(cx + hr * 0.25, head_y + 0.08)], fill=WHITE)

    # ---- arms (raised up holding trophy) ----
    shoulder_y = torso_top + 0.02
    shoulder_x_l = cx - tw * 0.9
    shoulder_x_r = cx + tw * 0.9

    # arm angles: both arms up, slight oscillation
    base_angle = -1.15  # pointing up
    arm_osc = 0.12 * math.sin(2 * math.pi * t + 1.2)

    def draw_arm(side):
        sx = shoulder_x_l if side < 0 else shoulder_x_r
        sy = shoulder_y
        # upper arm
        a1 = base_angle + arm_osc * side
        ex = sx + side * 0.10 * math.cos(a1)
        ey = sy - 0.14 * math.sin(-a1) if False else sy - 0.14
        # simpler: elbow goes up and slightly outward
        elbow_x = sx + side * 0.08
        elbow_y = sy - 0.16
        # forearm goes up toward trophy
        hand_x = cx + side * 0.06
        hand_y = elbow_y - 0.14

        # outline
        d.line([P(sx, sy), P(elbow_x, elbow_y)], fill=CYAN_DARK, width=int(0.055 * S), joint="curve")
        d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=CYAN_DARK, width=int(0.05 * S), joint="curve")
        # inner
        d.line([P(sx, sy), P(elbow_x, elbow_y)], fill=CYAN, width=int(0.035 * S), joint="curve")
        d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=CYAN, width=int(0.03 * S), joint="curve")
        # elbow joint
        er = 0.035
        d.ellipse([*P(elbow_x - er, elbow_y - er), *P(elbow_x + er, elbow_y + er)], fill=CYAN_DARK)
        d.ellipse([*P(elbow_x - er * 0.7, elbow_y - er * 0.7), *P(elbow_x + er * 0.7, elbow_y + er * 0.7)], fill=CYAN)
        # hand
        hr2 = 0.04
        d.ellipse([*P(hand_x - hr2, hand_y - hr2), *P(hand_x + hr2, hand_y + hr2)], fill=CYAN_DARK)
        d.ellipse([*P(hand_x - hr2 * 0.7, hand_y - hr2 * 0.7), *P(hand_x + hr2 * 0.7, hand_y + hr2 * 0.7)], fill=CYAN_HI)

        return hand_x, hand_y

    hl = draw_arm(-1)
    hr_hand = draw_arm(1)

    # ---- trophy ----
    trophy_cx = cx
    trophy_cy = 0.30 + 0.02 * bob
    tr = 0.10
    rot = trophy_rot * 0.25

    # cup body (polygon with rotation)
    def rot_pt(x, y, ang):
        ca, sa = math.cos(ang), math.sin(ang)
        return P(trophy_cx + x * ca - y * sa, trophy_cy + x * sa + y * ca)

    cup_pts = [
        rot_pt(-tr * 0.7, -tr * 0.5, rot),
        rot_pt(tr * 0.7, -tr * 0.5, rot),
        rot_pt(tr * 0.5, tr * 0.6, rot),
        rot_pt(-tr * 0.5, tr * 0.6, rot),
    ]
    d.polygon(cup_pts, fill=AMBER_DARK)
    cup_inner = [
        rot_pt(-tr * 0.55, -tr * 0.42, rot),
        rot_pt(tr * 0.55, -tr * 0.42, rot),
        rot_pt(tr * 0.38, tr * 0.5, rot),
        rot_pt(-tr * 0.38, tr * 0.5, rot),
    ]
    d.polygon(cup_inner, fill=AMBER)
    # highlight
    d.polygon([
        rot_pt(-tr * 0.45, -tr * 0.35, rot),
        rot_pt(-tr * 0.15, -tr * 0.35, rot),
        rot_pt(-tr * 0.1, tr * 0.3, rot),
        rot_pt(-tr * 0.35, tr * 0.3, rot),
    ], fill=AMBER_HI)

    # stem
    stem_pts = [
        rot_pt(-tr * 0.15, tr * 0.55, rot),
        rot_pt(tr * 0.15, tr * 0.55, rot),
        rot_pt(tr * 0.12, tr * 0.85, rot),
        rot_pt(-tr * 0.12, tr * 0.85, rot),
    ]
    d.polygon(stem_pts, fill=AMBER_DARK)
    stem_inner = [
        rot_pt(-tr * 0.1, tr * 0.58, rot),
        rot_pt(tr * 0.1, tr * 0.58, rot),
        rot_pt(tr * 0.08, tr * 0.8, rot),
        rot_pt(-tr * 0.08, tr * 0.8, rot),
    ]
    d.polygon(stem_inner, fill=AMBER)

    # base
    base_pts = [
        rot_pt(-tr * 0.35, tr * 0.82, rot),
        rot_pt(tr * 0.35, tr * 0.82, rot),
        rot_pt(tr * 0.28, tr * 1.0, rot),
        rot_pt(-tr * 0.28, tr * 1.0, rot),
    ]
    d.polygon(base_pts, fill=AMBER_DARK)
    base_inner = [
        rot_pt(-tr * 0.28, tr * 0.85, rot),
        rot_pt(tr * 0.28, tr * 0.85, rot),
        rot_pt(tr * 0.22, tr * 0.95, rot),
        rot_pt(-tr * 0.22, tr * 0.95, rot),
    ]
    d.polygon(base_inner, fill=AMBER_HI)

    # trophy rim highlight
    d.line([rot_pt(-tr * 0.65, -tr * 0.5, rot), rot_pt(tr * 0.65, -tr * 0.5, rot)],
           fill=WHITE, width=int(0.012 * S), joint="curve")

    # ---- sparkles ----
    sparkle_positions = [
        (trophy_cx - 0.16, trophy_cy - 0.12),
        (trophy_cx + 0.15, trophy_cy - 0.10),
        (trophy_cx - 0.12, trophy_cy + 0.14),
        (trophy_cx + 0.13, trophy_cy + 0.16),
        (trophy_cx - 0.20, trophy_cy + 0.02),
        (trophy_cx + 0.20, trophy_cy - 0.02),
    ]
    for i, (sx, sy) in enumerate(sparkle_positions):
        twinkle = 0.5 + 0.5 * math.sin(sparkle_phase * 2 + i * 1.3)
        size = 0.012 + 0.018 * twinkle
        # star shape (4-point)
        pts = [
            P(sx, sy - size),
            P(sx + size * 0.4, sy),
            P(sx, sy + size),
            P(sx - size * 0.4, sy),
        ]
        d.polygon(pts, fill=WHITE)
        # small glow
        g = size * 1.6
        d.ellipse([*P(sx - g * 0.5, sy - g * 0.5), *P(sx + g * 0.5, sy + g * 0.5)],
                  fill=(255, 255, 255, int(60 * twinkle)))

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
