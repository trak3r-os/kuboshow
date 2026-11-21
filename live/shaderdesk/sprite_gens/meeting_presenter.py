import math
import random
from PIL import Image, ImageDraw

TITLE = "Presenter at flipchart"
TAGS = ["business", "presenter", "flipchart", "chart", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

_rng = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic quantities
    bob = math.sin(2 * math.pi * t) * 0.012
    arm_swing = math.sin(2 * math.pi * t) * 0.55
    head_turn = math.sin(2 * math.pi * t + 0.4) * 0.06

    # palette
    CYAN = (40, 220, 255)
    CYAN_D = (10, 90, 120)
    CYAN_H = (170, 245, 255)
    MAG = (255, 60, 200)
    MAG_D = (110, 20, 80)
    MAG_H = (255, 170, 230)
    AMB = (255, 190, 60)
    AMB_D = (140, 90, 20)
    AMB_H = (255, 230, 150)
    LIME = (120, 240, 90)
    LIME_D = (40, 110, 30)
    LIME_H = (200, 255, 170)
    WHITE = (245, 250, 255)
    DARK = (20, 25, 35)

    # ---------- flipchart / whiteboard ----------
    board_x0, board_x1 = 0.60, 0.90
    board_y0, board_y1 = 0.22, 0.72
    # legs
    d.line([P(0.64, 0.72), P(0.62, 0.90)], fill=DARK, width=int(0.018 * S), joint="curve")
    d.line([P(0.86, 0.72), P(0.88, 0.90)], fill=DARK, width=int(0.018 * S), joint="curve")
    # board outline (dark)
    d.polygon([P(board_x0 - 0.012, board_y0 - 0.012),
               P(board_x1 + 0.012, board_y0 - 0.012),
               P(board_x1 + 0.012, board_y1 + 0.012),
               P(board_x0 - 0.012, board_y1 + 0.012)], fill=DARK)
    # board fill
    d.polygon([P(board_x0, board_y0), P(board_x1, board_y0),
               P(board_x1, board_y1), P(board_x0, board_y1)], fill=WHITE)
    # board highlight
    d.polygon([P(board_x0 + 0.02, board_y0 + 0.02),
               P(board_x1 - 0.02, board_y0 + 0.02),
               P(board_x1 - 0.02, board_y0 + 0.10),
               P(board_x0 + 0.02, board_y0 + 0.10)], fill=(220, 235, 245))

    # ---------- bar chart on board ----------
    bars = [
        (0.645, 0.30, CYAN, CYAN_D, CYAN_H),
        (0.695, 0.36, MAG, MAG_D, MAG_H),
        (0.745, 0.28, AMB, AMB_D, AMB_H),
        (0.795, 0.40, LIME, LIME_D, LIME_H),
    ]
    base_y = 0.66
    for i, (bx, hgt, col, cold, colh) in enumerate(bars):
        ph = math.sin(2 * math.pi * t + i * 1.3)
        h = hgt + 0.06 * ph
        h = max(0.10, min(0.42, h))
        bw = 0.035
        # outline
        d.polygon([P(bx - bw / 2 - 0.006, base_y + 0.006),
                   P(bx + bw / 2 + 0.006, base_y + 0.006),
                   P(bx + bw / 2 + 0.006, base_y - h - 0.006),
                   P(bx - bw / 2 - 0.006, base_y - h - 0.006)], fill=cold)
        # fill
        d.polygon([P(bx - bw / 2, base_y),
                   P(bx + bw / 2, base_y),
                   P(bx + bw / 2, base_y - h),
                   P(bx - bw / 2, base_y - h)], fill=col)
        # highlight strip
        d.polygon([P(bx - bw / 2 + 0.004, base_y - h + 0.01),
                   P(bx - bw / 2 + 0.012, base_y - h + 0.01),
                   P(bx - bw / 2 + 0.012, base_y - 0.02),
                   P(bx - bw / 2 + 0.004, base_y - 0.02)], fill=colh)
    # chart baseline
    d.line([P(0.63, base_y), P(0.86, base_y)], fill=DARK, width=int(0.008 * S))

    # ---------- presenter (side view, facing right) ----------
    cx = 0.42
    cy = 0.55 + bob

    # legs
    leg_swing = math.sin(2 * math.pi * t) * 0.10
    # back leg
    bx1, by1 = cx - 0.06, cy + 0.18
    bx2, by2 = cx - 0.10 + leg_swing, cy + 0.34
    d.line([P(bx1, by1), P(bx2, by2)], fill=DARK, width=int(0.055 * S), joint="curve")
    d.line([P(bx1, by1), P(bx2, by2)], fill=MAG_D, width=int(0.045 * S), joint="curve")
    d.ellipse([*P(bx2 - 0.035, by2 - 0.02), *P(bx2 + 0.045, by2 + 0.03)], fill=DARK)
    d.ellipse([*P(bx2 - 0.030, by2 - 0.015), *P(bx2 + 0.040, by2 + 0.025)], fill=MAG)
    # front leg
    fx1, fy1 = cx + 0.04, cy + 0.18
    fx2, fy2 = cx + 0.10 - leg_swing, cy + 0.34
    d.line([P(fx1, fy1), P(fx2, fy2)], fill=DARK, width=int(0.055 * S), joint="curve")
    d.line([P(fx1, fy1), P(fx2, fy2)], fill=MAG_D, width=int(0.045 * S), joint="curve")
    d.ellipse([*P(fx2 - 0.035, fy2 - 0.02), *P(fx2 + 0.045, fy2 + 0.03)], fill=DARK)
    d.ellipse([*P(fx2 - 0.030, fy2 - 0.015), *P(fx2 + 0.040, fy2 + 0.025)], fill=MAG)

    # torso
    torso = [
        P(cx - 0.10, cy - 0.12),
        P(cx + 0.10, cy - 0.12),
        P(cx + 0.12, cy + 0.18),
        P(cx - 0.12, cy + 0.18),
    ]
    d.polygon([P(cx - 0.11, cy - 0.13), P(cx + 0.11, cy - 0.13),
               P(cx + 0.13, cy + 0.19), P(cx - 0.13, cy + 0.19)], fill=DARK)
    d.polygon(torso, fill=CYAN)
    d.polygon([P(cx - 0.08, cy - 0.10), P(cx - 0.02, cy - 0.10),
               P(cx - 0.02, cy + 0.10), P(cx - 0.08, cy + 0.10)], fill=CYAN_H)
    d.polygon([P(cx + 0.06, cy - 0.10), P(cx + 0.10, cy - 0.10),
               P(cx + 0.11, cy + 0.16), P(cx + 0.06, cy + 0.16)], fill=CYAN_D)
    d.polygon([P(cx - 0.12, cy + 0.10), P(cx + 0.12, cy + 0.10),
               P(cx + 0.12, cy + 0.14), P(cx - 0.12, cy + 0.14)], fill=AMB)
    d.polygon([P(cx - 0.12, cy + 0.10), P(cx + 0.12, cy + 0.10),
               P(cx + 0.12, cy + 0.11), P(cx - 0.12, cy + 0.11)], fill=AMB_H)

    # neck
    d.line([P(cx, cy - 0.12), P(cx, cy - 0.20)], fill=DARK, width=int(0.05 * S))
    d.line([P(cx, cy - 0.12), P(cx, cy - 0.20)], fill=CYAN_D, width=int(0.04 * S))

    # head
    hx = cx + head_turn
    hy = cy - 0.28
    hr = 0.10
    d.ellipse([*P(hx - hr - 0.008, hy - hr - 0.008), *P(hx + hr + 0.008, hy + hr + 0.008)], fill=DARK)
    d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], fill=AMB)
    d.ellipse([*P(hx - hr * 0.7, hy - hr * 0.7), *P(hx - hr * 0.1, hy - hr * 0.1)], fill=AMB_H)
    # hair / cap
    d.polygon([P(hx - hr, hy - hr * 0.6), P(hx + hr, hy - hr * 0.6),
               P(hx + hr * 0.8, hy - hr * 1.1), P(hx - hr * 0.8, hy - hr * 1.1)], fill=DARK)
    d.polygon([P(hx - hr * 0.9, hy - hr * 0.7), P(hx + hr * 0.9, hy - hr * 0.7),
               P(hx + hr * 0.7, hy - hr * 1.05), P(hx - hr * 0.7, hy - hr * 1.05)], fill=MAG)
    # visor / eye
    d.ellipse([*P(hx + 0.02, hy - 0.03), *P(hx + 0.06, hy + 0.01)], fill=DARK)
    d.ellipse([*P(hx + 0.03, hy - 0.02), *P(hx + 0.05, hy + 0.00)], fill=WHITE)

    # ---------- arms ----------
    # back arm (pointing at chart)
    shoulder_b = (cx - 0.08, cy - 0.08)
    elbow_b = (cx - 0.20, cy - 0.02 + arm_swing * 0.15)
    hand_b = (cx - 0.30 + arm_swing * 0.12, cy - 0.10 + arm_swing * 0.20)
    d.line([P(*shoulder_b), P(*elbow_b)], fill=DARK, width=int(0.055 * S), joint="curve")
    d.line([P(*shoulder_b), P(*elbow_b)], fill=CYAN_D, width=int(0.045 * S), joint="curve")
    d.line([P(*elbow_b), P(*hand_b)], fill=DARK, width=int(0.055 * S), joint="curve")
    d.line([P(*elbow_b), P(*hand_b)], fill=CYAN_D, width=int(0.045 * S), joint="curve")
    d.ellipse([*P(elbow_b[0] - 0.03, elbow_b[1] - 0.03), *P(elbow_b[0] + 0.03, elbow_b[1] + 0.03)], fill=DARK)
    d.ellipse([*P(elbow_b[0] - 0.025, elbow_b[1] - 0.025), *P(elbow_b[0] + 0.025, elbow_b[1] + 0.025)], fill=CYAN)
    d.ellipse([*P(hand_b[0] - 0.035, hand_b[1] - 0.035), *P(hand_b[0] + 0.035, hand_b[1] + 0.035)], fill=DARK)
    d.ellipse([*P(hand_b[0] - 0.030, hand_b[1] - 0.030), *P(hand_b[0] + 0.030, hand_b[1] + 0.030)], fill=AMB)
    d.line([P(hand_b[0] + 0.02, hand_b[1]), P(hand_b[0] + 0.08, hand_b[1] - 0.02)],
           fill=DARK, width=int(0.018 * S), joint="curve")
    d.line([P(hand_b[0] + 0.02, hand_b[1]), P(hand_b[0] + 0.08, hand_b[1] - 0.02)],
           fill=AMB, width=int(0.014 * S), joint="curve")

    # front arm (holding marker)
    shoulder_f = (cx + 0.08, cy - 0.08)
    elbow_f = (cx + 0.18, cy + 0.02 - arm_swing * 0.10)
    hand_f = (cx + 0.24, cy - 0.06 - arm_swing * 0.15)
    d.line([P(*shoulder_f), P(*elbow_f)], fill=DARK, width=int(0.055 * S), joint="curve")
    d.line([P(*shoulder_f), P(*elbow_f)], fill=CYAN_D, width=int(0.045 * S), joint="curve")
    d.line([P(*elbow_f), P(*hand_f)], fill=DARK, width=int(0.055 * S), joint="curve")
    d.line([P(*elbow_f), P(*hand_f)], fill=CYAN_D, width=int(0.045 * S), joint="curve")
    d.ellipse([*P(elbow_f[0] - 0.03, elbow_f[1] - 0.03), *P(elbow_f[0] + 0.03, elbow_f[1] + 0.03)], fill=DARK)
    d.ellipse([*P(elbow_f[0] - 0.025, elbow_f[1] - 0.025), *P(elbow_f[0] + 0.025, elbow_f[1] + 0.025)], fill=CYAN)
    d.ellipse([*P(hand_f[0] - 0.035, hand_f[1] - 0.035), *P(hand_f[0] + 0.035, hand_f[1] + 0.035)], fill=DARK)
    d.ellipse([*P(hand_f[0] - 0.030, hand_f[1] - 0.030), *P(hand_f[0] + 0.030, hand_f[1] + 0.030)], fill=AMB)
    d.line([P(hand_f[0], hand_f[1] - 0.02), P(hand_f[0] + 0.06, hand_f[1] - 0.10)],
           fill=DARK, width=int(0.022 * S), joint="curve")
    d.line([P(hand_f[0], hand_f[1] - 0.02), P(hand_f[0] + 0.06, hand_f[1] - 0.10)],
           fill=MAG, width=int(0.016 * S), joint="curve")

    # ---------- sparkles ----------
    for i in range(3):
        ang = 2 * math.pi * t + i * 2.1
        sx = 0.50 + 0.06 * math.cos(ang)
        sy = 0.30 + 0.05 * math.sin(ang)
        r = 0.012 + 0.006 * math.sin(ang * 2)
        d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=WHITE)

    return img.resize((CELL, CELL), Image.LANCZOS)
