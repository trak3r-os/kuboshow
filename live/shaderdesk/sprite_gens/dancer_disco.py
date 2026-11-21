import math
import random
from PIL import Image, ImageDraw

TITLE = "Disco dancer"
TAGS = ["disco", "dancer", "neon", "sparkle"]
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
    sway = math.sin(2 * math.pi * t)              # hips sway
    bob = math.cos(2 * math.pi * 2 * t)           # body bob (2 cycles)
    arm_up = math.sin(2 * math.pi * t + 0.6)      # raised arm swing
    arm_dn = math.sin(2 * math.pi * t + 2.4)      # lowered arm swing
    leg_l = math.sin(2 * math.pi * t + 0.3)
    leg_r = math.sin(2 * math.pi * t + 1.9)
    head_tilt = math.sin(2 * math.pi * t + 1.1)

    # palette
    CYAN = (60, 230, 255)
    CYAN_DARK = (10, 60, 80)
    CYAN_HI = (200, 255, 255)
    MAG = (255, 60, 200)
    MAG_DARK = (80, 10, 60)
    MAG_HI = (255, 180, 240)
    AMBER = (255, 190, 60)
    AMBER_DARK = (90, 50, 10)
    AMBER_HI = (255, 240, 180)
    LIME = (140, 255, 90)
    LIME_DARK = (40, 80, 20)
    LIME_HI = (220, 255, 180)
    WHITE = (255, 255, 255)

    # ---- torso ----
    cx = 0.5 + 0.05 * sway
    cy = 0.55 + 0.03 * bob
    tw = 0.16
    th = 0.22

    torso_pts = [
        P(cx - tw, cy - th),
        P(cx + tw, cy - th),
        P(cx + tw * 1.1, cy + th * 0.9),
        P(cx - tw * 1.1, cy + th * 0.9),
    ]
    # outline
    d.polygon([(x + 4, y + 4) for x, y in torso_pts], fill=MAG_DARK)
    d.polygon(torso_pts, fill=MAG)
    # highlight
    d.polygon([
        P(cx - tw * 0.85, cy - th * 0.85),
        P(cx - tw * 0.25, cy - th * 0.85),
        P(cx - tw * 0.35, cy + th * 0.5),
        P(cx - tw * 0.85, cy + th * 0.5),
    ], fill=MAG_HI)
    # belt stripe
    d.polygon([
        P(cx - tw * 1.05, cy + th * 0.55),
        P(cx + tw * 1.05, cy + th * 0.55),
        P(cx + tw * 1.05, cy + th * 0.72),
        P(cx - tw * 1.05, cy + th * 0.72),
    ], fill=AMBER)
    d.polygon([
        P(cx - tw * 1.05, cy + th * 0.55),
        P(cx + tw * 1.05, cy + th * 0.55),
        P(cx + tw * 1.05, cy + th * 0.60),
        P(cx - tw * 1.05, cy + th * 0.60),
    ], fill=AMBER_HI)

    # ---- head ----
    hx = cx + 0.02 * head_tilt
    hy = cy - th - 0.10
    hr = 0.085
    d.ellipse([*P(hx - hr - 0.008, hy - hr - 0.008), *P(hx + hr + 0.008, hy + hr + 0.008)], fill=CYAN_DARK)
    d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], fill=CYAN)
    # highlight
    d.ellipse([*P(hx - hr * 0.6, hy - hr * 0.7), *P(hx - hr * 0.1, hy - hr * 0.2)], fill=CYAN_HI)
    # visor / face detail
    d.ellipse([*P(hx - hr * 0.55, hy - hr * 0.15), *P(hx + hr * 0.55, hy + hr * 0.25)], fill=(20, 30, 40))
    d.ellipse([*P(hx - hr * 0.35, hy - hr * 0.05), *P(hx - hr * 0.05, hy + hr * 0.10)], fill=WHITE)
    d.ellipse([*P(hx + hr * 0.15, hy - hr * 0.05), *P(hx + hr * 0.45, hy + hr * 0.10)], fill=WHITE)
    # hair tuft (secondary motion)
    hair_sw = math.sin(2 * math.pi * t + 0.9) * 0.02
    d.polygon([
        P(hx - hr * 0.9, hy - hr * 0.9),
        P(hx - hr * 0.4 + hair_sw, hy - hr * 1.25),
        P(hx + hr * 0.2 + hair_sw, hy - hr * 1.15),
        P(hx + hr * 0.7, hy - hr * 0.85),
    ], fill=LIME_DARK)
    d.polygon([
        P(hx - hr * 0.75, hy - hr * 0.85),
        P(hx - hr * 0.35 + hair_sw, hy - hr * 1.15),
        P(hx + hr * 0.15 + hair_sw, hy - hr * 1.05),
        P(hx + hr * 0.55, hy - hr * 0.80),
    ], fill=LIME)

    # ---- arms (forward kinematics) ----
    def draw_arm(shoulder, upper_len, lower_len, angle_up, angle_low, base_col, dark_col, hi_col):
        sx, sy = shoulder
        # upper segment
        ux = sx + math.cos(angle_up) * upper_len
        uy = sy + math.sin(angle_up) * upper_len
        # lower segment
        lx = ux + math.cos(angle_low) * lower_len
        ly = uy + math.sin(angle_low) * lower_len

        # outline lines (thicker, dark)
        d.line([P(sx, sy), P(ux, uy)], fill=dark_col, width=16, joint="curve")
        d.line([P(ux, uy), P(lx, ly)], fill=dark_col, width=14, joint="curve")
        # base lines
        d.line([P(sx, sy), P(ux, uy)], fill=base_col, width=12, joint="curve")
        d.line([P(ux, uy), P(lx, ly)], fill=base_col, width=10, joint="curve")
        # highlight lines (offset)
        d.line([P(sx - 0.01, sy - 0.01), P(ux - 0.01, uy - 0.01)], fill=hi_col, width=4, joint="curve")
        d.line([P(ux - 0.01, uy - 0.01), P(lx - 0.01, ly - 0.01)], fill=hi_col, width=3, joint="curve")

        # joints
        d.ellipse([*P(ux - 0.035, uy - 0.035), *P(ux + 0.035, uy + 0.035)], fill=dark_col)
        d.ellipse([*P(ux - 0.025, uy - 0.025), *P(ux + 0.025, uy + 0.025)], fill=base_col)
        # hand
        d.ellipse([*P(lx - 0.045, ly - 0.045), *P(lx + 0.045, ly + 0.045)], fill=dark_col)
        d.ellipse([*P(lx - 0.035, ly - 0.035), *P(lx + 0.035, ly + 0.035)], fill=base_col)
        d.ellipse([*P(lx - 0.02, ly - 0.025), *P(lx + 0.005, ly - 0.005)], fill=hi_col)
        return lx, ly

    # raised arm (pointing up-right)
    up_angle = -1.15 + 0.25 * arm_up
    low_angle = -1.55 + 0.20 * arm_up
    hand_x, hand_y = draw_arm(
        (cx + tw * 0.9, cy - th * 0.7),
        0.16, 0.14,
        up_angle, low_angle,
        CYAN, CYAN_DARK, CYAN_HI
    )

    # lowered arm (pointing down-left)
    dn_angle = 1.25 + 0.25 * arm_dn
    dn_low = 1.55 + 0.20 * arm_dn
    draw_arm(
        (cx - tw * 0.9, cy - th * 0.7),
        0.15, 0.13,
        dn_angle, dn_low,
        CYAN, CYAN_DARK, CYAN_HI
    )

    # ---- legs ----
    def draw_leg(hip, upper_len, lower_len, angle_up, angle_low):
        hx_, hy_ = hip
        ux = hx_ + math.cos(angle_up) * upper_len
        uy = hy_ + math.sin(angle_up) * upper_len
        lx = ux + math.cos(angle_low) * lower_len
        ly = uy + math.sin(angle_low) * lower_len

        d.line([P(hx_, hy_), P(ux, uy)], fill=LIME_DARK, width=18, joint="curve")
        d.line([P(ux, uy), P(lx, ly)], fill=LIME_DARK, width=16, joint="curve")
        d.line([P(hx_, hy_), P(ux, uy)], fill=LIME, width=14, joint="curve")
        d.line([P(ux, uy), P(lx, ly)], fill=LIME, width=12, joint="curve")
        d.line([P(hx_ - 0.01, hy_ - 0.01), P(ux - 0.01, uy - 0.01)], fill=LIME_HI, width=4, joint="curve")
        d.line([P(ux - 0.01, uy - 0.01), P(lx - 0.01, ly - 0.01)], fill=LIME_HI, width=3, joint="curve")

        # knee joint
        d.ellipse([*P(ux - 0.04, uy - 0.04), *P(ux + 0.04, uy + 0.04)], fill=LIME_DARK)
        d.ellipse([*P(ux - 0.03, uy - 0.03), *P(ux + 0.03, uy + 0.03)], fill=LIME)
        # shoe
        d.ellipse([*P(lx - 0.06, ly - 0.04), *P(lx + 0.06, ly + 0.05)], fill=AMBER_DARK)
        d.ellipse([*P(lx - 0.05, ly - 0.03), *P(lx + 0.05, ly + 0.04)], fill=AMBER)
        d.ellipse([*P(lx - 0.03, ly - 0.02), *P(lx + 0.01, ly + 0.01)], fill=AMBER_HI)

    leg_up_l = 1.35 + 0.30 * leg_l
    leg_low_l = 1.55 + 0.25 * leg_l
    draw_leg((cx - tw * 0.5, cy + th * 0.85), 0.17, 0.15, leg_up_l, leg_low_l)

    leg_up_r = 1.45 + 0.30 * leg_r
    leg_low_r = 1.65 + 0.25 * leg_r
    draw_leg((cx + tw * 0.5, cy + th * 0.85), 0.17, 0.15, leg_up_r, leg_low_r)

    # ---- sparkles near raised hand ----
    for i in range(6):
        phase = 2 * math.pi * (t + i / 6.0)
        r = 0.03 + 0.02 * math.sin(phase)
        sx = hand_x + 0.06 * math.cos(phase) + 0.04
        sy = hand_y - 0.06 + 0.05 * math.sin(phase)
        # clamp inside margin
        sx = max(0.10, min(0.90, sx))
        sy = max(0.10, min(0.90, sy))
        col = (255, 255, 255) if i % 2 == 0 else AMBER_HI
        d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=col)
        # tiny cross sparkle
        d.line([P(sx - r * 1.6, sy), P(sx + r * 1.6, sy)], fill=col, width=2)
        d.line([P(sx, sy - r * 1.6), P(sx, sy + r * 1.6)], fill=col, width=2)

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
