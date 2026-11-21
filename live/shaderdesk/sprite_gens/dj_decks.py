import math
import random
from PIL import Image, ImageDraw

TITLE = "DJ at the turntables"
TAGS = ["dj", "music", "neon", "loop", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # ---- periodic quantities ----
    bob = math.sin(2 * math.pi * t)              # body bob
    nod = math.sin(2 * math.pi * 2 * t)          # head nod (double beat)
    spin = 2 * math.pi * 3 * t                   # record rotation
    pump = math.sin(2 * math.pi * 2 * t + 0.6)   # raised hand pump
    scratch = math.sin(2 * math.pi * 3 * t + 1.2) # scratching hand

    # ---- palette ----
    CYAN = (60, 220, 255)
    CYAN_D = (10, 90, 120)
    CYAN_H = (170, 245, 255)
    MAG = (255, 70, 200)
    MAG_D = (110, 20, 80)
    MAG_H = (255, 170, 230)
    AMB = (255, 190, 60)
    AMB_D = (120, 70, 10)
    AMB_H = (255, 230, 150)
    LIME = (140, 255, 90)
    LIME_D = (50, 120, 30)
    WHITE = (255, 255, 255)

    def outline_ellipse(cx, cy, rx, ry, fill):
        d.ellipse([*P(cx - rx - 0.012, cy - ry - 0.012),
                   *P(cx + rx + 0.012, cy + ry + 0.012)], fill=fill)

    def outline_poly(pts, fill):
        # slightly expanded polygon for dark outline
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        exp = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            L = math.hypot(dx, dy) or 1.0
            exp.append((x + dx / L * 0.012, y + dy / L * 0.012))
        d.polygon([P(x, y) for x, y in exp], fill=fill)

    def outline_line(a, b, w, fill):
        d.line([P(*a), P(*b)], fill=fill, width=int(w * S + 4), joint="curve")

    # =========================================================
    # TURNTABLES (behind DJ)
    # =========================================================
    table_y = 0.78
    for side, cx in [(-1, 0.30), (1, 0.70)]:
        # table body
        outline_poly([(cx - 0.13, table_y), (cx + 0.13, table_y),
                      (cx + 0.11, table_y + 0.10), (cx - 0.11, table_y + 0.10)],
                     MAG_D)
        d.polygon([P(cx - 0.12, table_y), P(cx + 0.12, table_y),
                   P(cx + 0.10, table_y + 0.09), P(cx - 0.10, table_y + 0.09)],
                  fill=MAG)
        # top highlight
        d.polygon([P(cx - 0.11, table_y), P(cx + 0.11, table_y),
                   P(cx + 0.09, table_y + 0.03), P(cx - 0.09, table_y + 0.03)],
                  fill=MAG_H)

        # record platter
        rec_cx = cx
        rec_cy = table_y - 0.02
        rr = 0.10
        outline_ellipse(rec_cx, rec_cy, rr, rr * 0.55, CYAN_D)
        d.ellipse([*P(rec_cx - rr, rec_cy - rr * 0.55),
                   *P(rec_cx + rr, rec_cy + rr * 0.55)], fill=CYAN)
        # spinning grooves
        for k in range(3):
            ang = spin + k * (2 * math.pi / 3)
            gx = rec_cx + math.cos(ang) * rr * 0.55
            gy = rec_cy + math.sin(ang) * rr * 0.30
            d.ellipse([*P(gx - 0.018, gy - 0.010),
                       *P(gx + 0.018, gy + 0.010)], fill=CYAN_H)
        # center label
        d.ellipse([*P(rec_cx - 0.022, rec_cy - 0.012),
                   *P(rec_cx + 0.022, rec_cy + 0.012)], fill=AMB)
        d.ellipse([*P(rec_cx - 0.010, rec_cy - 0.006),
                   *P(rec_cx + 0.010, rec_cy + 0.006)], fill=AMB_D)

    # =========================================================
    # DJ BODY
    # =========================================================
    body_cx = 0.50
    body_cy = 0.55 + bob * 0.02

    # torso
    torso = [(body_cx - 0.14, body_cy - 0.10),
             (body_cx + 0.14, body_cy - 0.10),
             (body_cx + 0.16, body_cy + 0.14),
             (body_cx - 0.16, body_cy + 0.14)]
    outline_poly(torso, CYAN_D)
    d.polygon([P(*p) for p in torso], fill=CYAN)
    # torso highlight (upper-left)
    d.polygon([P(body_cx - 0.12, body_cy - 0.08),
               P(body_cx - 0.02, body_cy - 0.08),
               P(body_cx - 0.04, body_cy + 0.10),
               P(body_cx - 0.12, body_cy + 0.10)], fill=CYAN_H)
    # torso shade (lower-right)
    d.polygon([P(body_cx + 0.06, body_cy - 0.08),
               P(body_cx + 0.14, body_cy - 0.08),
               P(body_cx + 0.15, body_cy + 0.12),
               P(body_cx + 0.06, body_cy + 0.12)], fill=CYAN_D)

    # belt stripe
    d.polygon([P(body_cx - 0.15, body_cy + 0.06),
               P(body_cx + 0.15, body_cy + 0.06),
               P(body_cx + 0.15, body_cy + 0.09),
               P(body_cx - 0.15, body_cy + 0.09)], fill=AMB)
    d.polygon([P(body_cx - 0.15, body_cy + 0.06),
               P(body_cx + 0.15, body_cy + 0.06),
               P(body_cx + 0.15, body_cy + 0.07),
               P(body_cx - 0.15, body_cy + 0.07)], fill=AMB_H)

    # =========================================================
    # HEAD (with headphones)
    # =========================================================
    head_cx = body_cx + nod * 0.015
    head_cy = body_cy - 0.20 + nod * 0.012
    hr = 0.10

    outline_ellipse(head_cx, head_cy, hr, hr, CYAN_D)
    d.ellipse([*P(head_cx - hr, head_cy - hr),
               *P(head_cx + hr, head_cy + hr)], fill=CYAN)
    # head highlight
    d.ellipse([*P(head_cx - hr * 0.7, head_cy - hr * 0.7),
               *P(head_cx - hr * 0.1, head_cy - hr * 0.1)], fill=CYAN_H)
    # head shade
    d.ellipse([*P(head_cx + hr * 0.2, head_cy + hr * 0.1),
               *P(head_cx + hr * 0.9, head_cy + hr * 0.8)], fill=CYAN_D)

    # visor / face band
    d.polygon([P(head_cx - hr * 0.85, head_cy - 0.02),
               P(head_cx + hr * 0.85, head_cy - 0.02),
               P(head_cx + hr * 0.80, head_cy + 0.03),
               P(head_cx - hr * 0.80, head_cy + 0.03)], fill=MAG)
    d.polygon([P(head_cx - hr * 0.85, head_cy - 0.02),
               P(head_cx + hr * 0.85, head_cy - 0.02),
               P(head_cx + hr * 0.85, head_cy - 0.01),
               P(head_cx - hr * 0.85, head_cy - 0.01)], fill=MAG_H)

    # headphones
    for side in (-1, 1):
        hx = head_cx + side * hr * 0.95
        outline_ellipse(hx, head_cy, 0.035, 0.055, MAG_D)
        d.ellipse([*P(hx - 0.030, head_cy - 0.050),
                   *P(hx + 0.030, head_cy + 0.050)], fill=MAG)
        d.ellipse([*P(hx - 0.020, head_cy - 0.040),
                   *P(hx + 0.010, head_cy - 0.010)], fill=MAG_H)
    # headband
    d.line([P(head_cx - hr * 0.95, head_cy - hr * 0.55),
            P(head_cx, head_cy - hr * 1.05),
            P(head_cx + hr * 0.95, head_cy - hr * 0.55)],
           fill=MAG_D, width=int(0.022 * S), joint="curve")
    d.line([P(head_cx - hr * 0.95, head_cy - hr * 0.55),
            P(head_cx, head_cy - hr * 1.05),
            P(head_cx + hr * 0.95, head_cy - hr * 0.55)],
           fill=MAG, width=int(0.014 * S), joint="curve")

    # =========================================================
    # ARMS
    # =========================================================
    shoulder_y = body_cy - 0.06

    # ---- LEFT arm: scratching the left record ----
    sh_l = (body_cx - 0.14, shoulder_y)
    # upper arm angle: reaches down toward left turntable
    a1 = math.pi * 0.55 + scratch * 0.15
    elbow_l = (sh_l[0] - 0.10 * math.cos(a1), sh_l[1] + 0.10 * math.sin(a1))
    # lower arm reaches to record
    a2 = math.pi * 0.35 + scratch * 0.25
    hand_l = (elbow_l[0] - 0.10 * math.cos(a2), elbow_l[1] + 0.10 * math.sin(a2))

    outline_line(sh_l, elbow_l, 0.045, CYAN_D)
    d.line([P(*sh_l), P(*elbow_l)], fill=CYAN, width=int(0.040 * S), joint="curve")
    d.line([P(*sh_l), P(*elbow_l)], fill=CYAN_H, width=int(0.018 * S), joint="curve")

    outline_line(elbow_l, hand_l, 0.040, CYAN_D)
    d.line([P(*elbow_l), P(*hand_l)], fill=CYAN, width=int(0.035 * S), joint="curve")
    d.line([P(*elbow_l), P(*hand_l)], fill=CYAN_H, width=int(0.015 * S), joint="curve")

    # elbow joint
    outline_ellipse(elbow_l[0], elbow_l[1], 0.035, 0.035, CYAN_D)
    d.ellipse([*P(elbow_l[0] - 0.030, elbow_l[1] - 0.030),
               *P(elbow_l[0] + 0.030, elbow_l[1] + 0.030)], fill=CYAN)
    d.ellipse([*P(elbow_l[0] - 0.020, elbow_l[1] - 0.020),
               *P(elbow_l[0] + 0.005, elbow_l[1] - 0.005)], fill=CYAN_H)

    # left hand (on record)
    outline_ellipse(hand_l[0], hand_l[1], 0.035, 0.030, CYAN_D)
    d.ellipse([*P(hand_l[0] - 0.030, hand_l[1] - 0.025),
               *P(hand_l[0] + 0.030, hand_l[1] + 0.025)], fill=CYAN)
    d.ellipse([*P(hand_l[0] - 0.020, hand_l[1] - 0.018),
               *P(hand_l[0] + 0.005, hand_l[1] - 0.005)], fill=CYAN_H)

    # ---- RIGHT arm: raised and pumping ----
    sh_r = (body_cx + 0.14, shoulder_y)
    a3 = -math.pi * 0.55 + pump * 0.35
    elbow_r = (sh_r[0] + 0.10 * math.cos(a3), sh_r[1] + 0.10 * math.sin(a3))
    a4 = -math.pi * 0.85 + pump * 0.45
    hand_r = (elbow_r[0] + 0.10 * math.cos(a4), elbow_r[1] + 0.10 * math.sin(a4))

    outline_line(sh_r, elbow_r, 0.045, CYAN_D)
    d.line([P(*sh_r), P(*elbow_r)], fill=CYAN, width=int(0.040 * S), joint="curve")
    d.line([P(*sh_r), P(*elbow_r)], fill=CYAN_H, width=int(0.018 * S), joint="curve")

    outline_line(elbow_r, hand_r, 0.040, CYAN_D)
    d.line([P(*elbow_r), P(*hand_r)], fill=CYAN, width=int(0.035 * S), joint="curve")
    d.line([P(*elbow_r), P(*hand_r)], fill=CYAN_H, width=int(0.015 * S), joint="curve")

    outline_ellipse(elbow_r[0], elbow_r[1], 0.035, 0.035, CYAN_D)
    d.ellipse([*P(elbow_r[0] - 0.030, elbow_r[1] - 0.030),
               *P(elbow_r[0] + 0.030, elbow_r[1] + 0.030)], fill=CYAN)
    d.ellipse([*P(elbow_r[0] - 0.020, elbow_r[1] - 0.020),
               *P(elbow_r[0] + 0.005, elbow_r[1] - 0.005)], fill=CYAN_H)

    # right hand (raised fist)
    outline_ellipse(hand_r[0], hand_r[1], 0.040, 0.035, CYAN_D)
    d.ellipse([*P(hand_r[0] - 0.035, hand_r[1] - 0.030),
               *P(hand_r[0] + 0.035, hand_r[1] + 0.030)], fill=CYAN)
    d.ellipse([*P(hand_r[0] - 0.025, hand_r[1] - 0.022),
               *P(hand_r[0] + 0.005, hand_r[1] - 0.005)], fill=CYAN_H)

    # =========================================================
    # SPARKLES / secondary motion (periodic)
    # =========================================================
    sparkle_positions = [
        (0.22, 0.30, 1.0),
        (0.78, 0.28, 2.0),
        (0.30, 0.20, 3.0),
        (0.70, 0.18, 4.0),
    ]
    for sx, sy, phase in sparkle_positions:
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * t + phase)
        r = 0.018 * pulse
        if r > 0.005:
            d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=AMB_H)
            d.ellipse([*P(sx - r * 0.5, sy - r * 0.5),
                       *P(sx + r * 0.5, sy + r * 0.5)], fill=WHITE)

    # small floating notes
    for i in range(3):
        nx = 0.18 + i * 0.22
        ny = 0.15 + 0.05 * math.sin(2 * math.pi * t + i * 1.7)
        d.ellipse([*P(nx - 0.012, ny - 0.012), *P(nx + 0.012, ny + 0.012)], fill=LIME)
        d.line([P(nx + 0.010, ny - 0.010), P(nx + 0.010, ny - 0.045)],
               fill=LIME_D, width=int(0.008 * S), joint="curve")

    return img.resize((CELL, CELL), Image.LANCZOS)
