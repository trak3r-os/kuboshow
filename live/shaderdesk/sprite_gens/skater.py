import math
import random
from PIL import Image, ImageDraw, ImageFilter

TITLE = "Ollie skateboarder"
TAGS = ["skate", "neon", "vj", "loop"]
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
    bob = math.sin(2 * math.pi * t)            # body bob
    crouch = 0.5 + 0.5 * math.cos(2 * math.pi * t)  # 0..1 crouch cycle
    board_tilt = math.sin(2 * math.pi * t) * 0.18
    board_lift = 0.5 + 0.5 * math.sin(2 * math.pi * t + 0.6)
    arm_swing = math.sin(2 * math.pi * t + 1.2)

    # palette
    CYAN = (40, 220, 255)
    CYAN_DARK = (10, 60, 80)
    CYAN_HI = (180, 250, 255)
    MAG = (255, 60, 200)
    MAG_DARK = (80, 10, 60)
    MAG_HI = (255, 180, 230)
    AMBER = (255, 190, 40)
    AMBER_DARK = (90, 50, 10)
    AMBER_HI = (255, 240, 160)
    LIME = (120, 255, 90)
    LIME_DARK = (30, 80, 20)
    LIME_HI = (200, 255, 170)
    WHITE = (255, 255, 255)

    # ---- ground shadow (soft ellipse) ----
    sh_y = 0.86
    sh_w = 0.30 + 0.06 * board_lift
    d.ellipse([*P(0.5 - sh_w, sh_y - 0.02), *P(0.5 + sh_w, sh_y + 0.02)],
              fill=(20, 20, 30, 60))

    # ---- skateboard ----
    # board center
    bx = 0.50
    by = 0.80 - 0.06 * board_lift
    bw = 0.34
    bh = 0.055
    tilt = board_tilt

    def rot(px, py, cx, cy, ang):
        c = math.cos(ang)
        s = math.sin(ang)
        return (cx + (px - cx) * c - (py - cy) * s,
                cy + (px - cx) * s + (py - cy) * c)

    # board outline
    corners = [
        rot(bx - bw, by - bh, bx, by, tilt),
        rot(bx + bw, by - bh, bx, by, tilt),
        rot(bx + bw, by + bh, bx, by, tilt),
        rot(bx - bw, by + bh, bx, by, tilt),
    ]
    d.polygon([P(x, y) for x, y in corners], fill=MAG_DARK)
    # board base
    corners2 = [
        rot(bx - bw * 0.95, by - bh * 0.85, bx, by, tilt),
        rot(bx + bw * 0.95, by - bh * 0.85, bx, by, tilt),
        rot(bx + bw * 0.95, by + bh * 0.85, bx, by, tilt),
        rot(bx - bw * 0.95, by + bh * 0.85, bx, by, tilt),
    ]
    d.polygon([P(x, y) for x, y in corners2], fill=MAG)
    # board highlight stripe
    hi = [
        rot(bx - bw * 0.9, by - bh * 0.5, bx, by, tilt),
        rot(bx + bw * 0.9, by - bh * 0.5, bx, by, tilt),
        rot(bx + bw * 0.9, by - bh * 0.2, bx, by, tilt),
        rot(bx - bw * 0.9, by - bh * 0.2, bx, by, tilt),
    ]
    d.polygon([P(x, y) for x, y in hi], fill=MAG_HI)

    # wheels
    for wx in (bx - bw * 0.75, bx + bw * 0.75):
        wc = rot(wx, by + bh * 0.9, bx, by, tilt)
        d.ellipse([*P(wc[0] - 0.035, wc[1] - 0.035), *P(wc[0] + 0.035, wc[1] + 0.035)],
                  fill=CYAN_DARK)
        d.ellipse([*P(wc[0] - 0.025, wc[1] - 0.025), *P(wc[0] + 0.025, wc[1] + 0.025)],
                  fill=CYAN)

    # ---- legs (forward kinematics) ----
    hip_x = 0.50
    hip_y = 0.62 - 0.04 * crouch + 0.02 * bob

    # back leg
    knee_ang = math.pi * 0.5 + 0.35 * crouch
    knee_x = hip_x - 0.10 - 0.05 * crouch
    knee_y = hip_y + 0.12 + 0.06 * crouch
    foot_x = knee_x - 0.06 + 0.04 * crouch
    foot_y = by - bh * 0.9

    # back leg outline
    d.line([P(hip_x, hip_y), P(knee_x, knee_y)], fill=LIME_DARK, width=int(0.055 * S), joint="curve")
    d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=LIME_DARK, width=int(0.055 * S), joint="curve")
    # back leg fill
    d.line([P(hip_x, hip_y), P(knee_x, knee_y)], fill=LIME, width=int(0.045 * S), joint="curve")
    d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=LIME, width=int(0.045 * S), joint="curve")
    # knee joint
    d.ellipse([*P(knee_x - 0.035, knee_y - 0.035), *P(knee_x + 0.035, knee_y + 0.035)], fill=LIME_DARK)
    d.ellipse([*P(knee_x - 0.025, knee_y - 0.025), *P(knee_x + 0.025, knee_y + 0.025)], fill=LIME)
    # shoe
    d.ellipse([*P(foot_x - 0.055, foot_y - 0.03), *P(foot_x + 0.055, foot_y + 0.03)], fill=CYAN_DARK)
    d.ellipse([*P(foot_x - 0.045, foot_y - 0.025), *P(foot_x + 0.045, foot_y + 0.025)], fill=CYAN)

    # front leg
    knee2_x = hip_x + 0.10 + 0.05 * crouch
    knee2_y = hip_y + 0.12 + 0.06 * crouch
    foot2_x = knee2_x + 0.06 - 0.04 * crouch
    foot2_y = by - bh * 0.9

    d.line([P(hip_x, hip_y), P(knee2_x, knee2_y)], fill=LIME_DARK, width=int(0.055 * S), joint="curve")
    d.line([P(knee2_x, knee2_y), P(foot2_x, foot2_y)], fill=LIME_DARK, width=int(0.055 * S), joint="curve")
    d.line([P(hip_x, hip_y), P(knee2_x, knee2_y)], fill=LIME, width=int(0.045 * S), joint="curve")
    d.line([P(knee2_x, knee2_y), P(foot2_x, foot2_y)], fill=LIME, width=int(0.045 * S), joint="curve")
    d.ellipse([*P(knee2_x - 0.035, knee2_y - 0.035), *P(knee2_x + 0.035, knee2_y + 0.035)], fill=LIME_DARK)
    d.ellipse([*P(knee2_x - 0.025, knee2_y - 0.025), *P(knee2_x + 0.025, knee2_y + 0.025)], fill=LIME)
    d.ellipse([*P(foot2_x - 0.055, foot2_y - 0.03), *P(foot2_x + 0.055, foot2_y + 0.03)], fill=CYAN_DARK)
    d.ellipse([*P(foot2_x - 0.045, foot2_y - 0.025), *P(foot2_x + 0.045, foot2_y + 0.025)], fill=CYAN)

    # ---- torso ----
    torso_top = hip_y - 0.20 + 0.03 * crouch
    torso_bot = hip_y + 0.02
    tw = 0.13 + 0.02 * crouch

    # torso outline
    d.polygon([
        P(hip_x - tw, torso_bot),
        P(hip_x + tw, torso_bot),
        P(hip_x + tw * 0.9, torso_top),
        P(hip_x - tw * 0.9, torso_top),
    ], fill=AMBER_DARK)
    # torso fill
    d.polygon([
        P(hip_x - tw * 0.92, torso_bot - 0.01),
        P(hip_x + tw * 0.92, torso_bot - 0.01),
        P(hip_x + tw * 0.82, torso_top + 0.01),
        P(hip_x - tw * 0.82, torso_top + 0.01),
    ], fill=AMBER)
    # torso highlight
    d.polygon([
        P(hip_x - tw * 0.85, torso_bot - 0.02),
        P(hip_x - tw * 0.55, torso_bot - 0.02),
        P(hip_x - tw * 0.55, torso_top + 0.02),
        P(hip_x - tw * 0.75, torso_top + 0.02),
    ], fill=AMBER_HI)
    # belt stripe
    d.polygon([
        P(hip_x - tw * 0.9, hip_y - 0.02),
        P(hip_x + tw * 0.9, hip_y - 0.02),
        P(hip_x + tw * 0.9, hip_y + 0.01),
        P(hip_x - tw * 0.9, hip_y + 0.01),
    ], fill=MAG_DARK)
    d.polygon([
        P(hip_x - tw * 0.85, hip_y - 0.015),
        P(hip_x + tw * 0.85, hip_y - 0.015),
        P(hip_x + tw * 0.85, hip_y + 0.005),
        P(hip_x - tw * 0.85, hip_y + 0.005),
    ], fill=MAG)

    # ---- arms ----
    sh_x = hip_x
    sh_y = torso_top + 0.02

    # back arm (swings)
    a1 = math.pi * 0.6 + arm_swing * 0.5
    elbow_x = sh_x - 0.10 - 0.04 * arm_swing
    elbow_y = sh_y + 0.08 + 0.03 * arm_swing
    hand_x = elbow_x - 0.06 - 0.03 * arm_swing
    hand_y = elbow_y + 0.10 + 0.02 * arm_swing

    d.line([P(sh_x, sh_y), P(elbow_x, elbow_y)], fill=CYAN_DARK, width=int(0.045 * S), joint="curve")
    d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=CYAN_DARK, width=int(0.045 * S), joint="curve")
    d.line([P(sh_x, sh_y), P(elbow_x, elbow_y)], fill=CYAN, width=int(0.035 * S), joint="curve")
    d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=CYAN, width=int(0.035 * S), joint="curve")
    d.ellipse([*P(elbow_x - 0.03, elbow_y - 0.03), *P(elbow_x + 0.03, elbow_y + 0.03)], fill=CYAN_DARK)
    d.ellipse([*P(elbow_x - 0.022, elbow_y - 0.022), *P(elbow_x + 0.022, elbow_y + 0.022)], fill=CYAN)
    d.ellipse([*P(hand_x - 0.035, hand_y - 0.035), *P(hand_x + 0.035, hand_y + 0.035)], fill=CYAN_DARK)
    d.ellipse([*P(hand_x - 0.025, hand_y - 0.025), *P(hand_x + 0.025, hand_y + 0.025)], fill=CYAN_HI)

    # front arm (swings opposite)
    a2 = math.pi * 0.4 - arm_swing * 0.5
    elbow2_x = sh_x + 0.10 + 0.04 * arm_swing
    elbow2_y = sh_y + 0.08 - 0.03 * arm_swing
    hand2_x = elbow2_x + 0.06 + 0.03 * arm_swing
    hand2_y = elbow2_y + 0.10 - 0.02 * arm_swing

    d.line([P(sh_x, sh_y), P(elbow2_x, elbow2_y)], fill=CYAN_DARK, width=int(0.045 * S), joint="curve")
    d.line([P(elbow2_x, elbow2_y), P(hand2_x, hand2_y)], fill=CYAN_DARK, width=int(0.045 * S), joint="curve")
    d.line([P(sh_x, sh_y), P(elbow2_x, elbow2_y)], fill=CYAN, width=int(0.035 * S), joint="curve")
    d.line([P(elbow2_x, elbow2_y), P(hand2_x, hand2_y)], fill=CYAN, width=int(0.035 * S), joint="curve")
    d.ellipse([*P(elbow2_x - 0.03, elbow2_y - 0.03), *P(elbow2_x + 0.03, elbow2_y + 0.03)], fill=CYAN_DARK)
    d.ellipse([*P(elbow2_x - 0.022, elbow2_y - 0.022), *P(elbow2_x + 0.022, elbow2_y + 0.022)], fill=CYAN)
    d.ellipse([*P(hand2_x - 0.035, hand2_y - 0.035), *P(hand2_x + 0.035, hand2_y + 0.035)], fill=CYAN_DARK)
    d.ellipse([*P(hand2_x - 0.025, hand2_y - 0.025), *P(hand2_x + 0.025, hand2_y + 0.025)], fill=CYAN_HI)

    # ---- head ----
    head_x = hip_x + 0.02 * bob
    head_y = torso_top - 0.10 + 0.02 * bob
    hr = 0.075

    # head outline
    d.ellipse([*P(head_x - hr, head_y - hr), *P(head_x + hr, head_y + hr)], fill=AMBER_DARK)
    # head fill
    d.ellipse([*P(head_x - hr * 0.92, head_y - hr * 0.92), *P(head_x + hr * 0.92, head_y + hr * 0.92)], fill=AMBER)
    # head highlight
    d.ellipse([*P(head_x - hr * 0.55, head_y - hr * 0.65), *P(head_x - hr * 0.1, head_y - hr * 0.25)], fill=AMBER_HI)

    # visor / face detail
    d.ellipse([*P(head_x - hr * 0.45, head_y - hr * 0.15), *P(head_x + hr * 0.45, head_y + hr * 0.15)], fill=CYAN_DARK)
    d.ellipse([*P(head_x - hr * 0.35, head_y - hr * 0.10), *P(head_x + hr * 0.35, head_y + hr * 0.10)], fill=CYAN)
    # eye glint
    d.ellipse([*P(head_x - hr * 0.15, head_y - hr * 0.05), *P(head_x - hr * 0.02, head_y + hr * 0.05)], fill=WHITE)

    # hair / cap
    d.polygon([
        P(head_x - hr * 0.9, head_y - hr * 0.6),
        P(head_x - hr * 0.5, head_y - hr * 1.1),
        P(head_x + hr * 0.3, head_y - hr * 1.15),
        P(head_x + hr * 0.9, head_y - hr * 0.5),
    ], fill=MAG_DARK)
    d.polygon([
        P(head_x - hr * 0.8, head_y - hr * 0.55),
        P(head_x - hr * 0.45, head_y - hr * 1.0),
        P(head_x + hr * 0.25, head_y - hr * 1.05),
        P(head_x + hr * 0.8, head_y - hr * 0.45),
    ], fill=MAG)
    d.polygon([
        P(head_x - hr * 0.6, head_y - hr * 0.55),
        P(head_x - hr * 0.35, head_y - hr * 0.95),
        P(head_x + hr * 0.1, head_y - hr * 0.95),
        P(head_x + hr * 0.3, head_y - hr * 0.5),
    ], fill=MAG_HI)

    # ---- sparkles (periodic) ----
    for i in range(4):
        ang = 2 * math.pi * t + i * math.pi / 2
        sx = 0.5 + 0.28 * math.cos(ang)
        sy = 0.35 + 0.18 * math.sin(ang)
        sr = 0.012 + 0.008 * (0.5 + 0.5 * math.sin(2 * math.pi * t + i))
        d.ellipse([*P(sx - sr, sy - sr), *P(sx + sr, sy + sr)], fill=WHITE)

    # ---- motion lines (periodic) ----
    for i in range(3):
        ang = 2 * math.pi * t + i * 0.8
        lx = 0.5 + 0.22 * math.cos(ang)
        ly = 0.55 + 0.15 * math.sin(ang)
        d.line([P(lx, ly), P(lx + 0.04, ly - 0.03)], fill=CYAN_HI, width=int(0.008 * S))

    return img.resize((CELL, CELL), Image.LANCZOS)
