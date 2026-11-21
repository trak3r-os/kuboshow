import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon drummer"
TAGS = ["drummer", "music", "neon", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

R = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic quantities
    bob = math.sin(2 * math.pi * t) * 0.02
    nod = math.sin(2 * math.pi * 2 * t) * 0.03
    arm_l = math.sin(2 * math.pi * t)          # left arm phase
    arm_r = math.sin(2 * math.pi * t + math.pi)  # right arm opposite
    cym_shake = math.sin(2 * math.pi * 3 * t) * 0.04
    hat_shake = math.cos(2 * math.pi * 4 * t) * 0.03

    # palette
    CYAN = (40, 220, 255)
    CYAN_D = (10, 60, 80)
    CYAN_H = (180, 250, 255)
    MAG = (255, 60, 200)
    MAG_D = (80, 10, 60)
    MAG_H = (255, 180, 230)
    AMB = (255, 190, 40)
    AMB_D = (90, 50, 10)
    AMB_H = (255, 240, 160)
    LIME = (120, 255, 80)
    LIME_D = (30, 80, 20)
    LIME_H = (200, 255, 160)
    WHITE = (255, 255, 255)
    DARK = (20, 20, 30)

    def outline_ellipse(cx, cy, rx, ry, col_dark):
        d.ellipse([*P(cx - rx - 0.012, cy - ry - 0.012),
                   *P(cx + rx + 0.012, cy + ry + 0.012)], fill=col_dark)

    def outline_poly(pts, col_dark):
        d.polygon([P(x, y) for (x, y) in pts], fill=col_dark)

    def outline_line(x0, y0, x1, y1, w, col_dark):
        d.line([P(x0, y0), P(x1, y1)], fill=col_dark, width=int(w * S) + 6, joint="curve")

    # ---------- DRUMS (behind body) ----------
    # kick drum
    kx, ky = 0.5, 0.80 + bob * 0.5
    krx, kry = 0.20, 0.16
    outline_ellipse(kx, ky, krx, kry, MAG_D)
    d.ellipse([*P(kx - krx, ky - kry), *P(kx + krx, ky + kry)], fill=MAG)
    d.ellipse([*P(kx - krx * 0.55, ky - kry * 0.55),
               *P(kx - krx * 0.15, ky - kry * 0.15)], fill=MAG_H)
    # kick drum rim
    d.ellipse([*P(kx - krx, ky - kry), *P(kx + krx, ky + kry)],
              outline=AMB_D, width=4)

    # two toms
    for i, (tx, ty, tr) in enumerate([(0.32, 0.66, 0.09), (0.68, 0.66, 0.09)]):
        ty += bob * 0.4
        outline_ellipse(tx, ty, tr, tr * 0.85, CYAN_D)
        d.ellipse([*P(tx - tr, ty - tr * 0.85), *P(tx + tr, ty + tr * 0.85)], fill=CYAN)
        d.ellipse([*P(tx - tr * 0.5, ty - tr * 0.6),
                   *P(tx - tr * 0.1, ty - tr * 0.2)], fill=CYAN_H)
        d.ellipse([*P(tx - tr, ty - tr * 0.85), *P(tx + tr, ty + tr * 0.85)],
                  outline=AMB_D, width=3)

    # hi-hat stand
    hx, hy = 0.78, 0.70 + hat_shake
    outline_line(hx, hy + 0.10, hx, hy + 0.22, 0.02, DARK)
    d.line([P(hx, hy + 0.10), P(hx, hy + 0.22)], fill=AMB_D, width=int(0.02 * S))
    # hi-hat cymbal
    outline_ellipse(hx, hy, 0.09, 0.035, AMB_D)
    d.ellipse([*P(hx - 0.09, hy - 0.035), *P(hx + 0.09, hy + 0.035)], fill=AMB)
    d.ellipse([*P(hx - 0.05, hy - 0.025), *P(hx - 0.02, hy - 0.01)], fill=AMB_H)

    # crash cymbal
    cx, cy = 0.22, 0.62 + cym_shake
    outline_line(cx, cy + 0.08, cx, cy + 0.20, 0.02, DARK)
    d.line([P(cx, cy + 0.08), P(cx, cy + 0.20)], fill=AMB_D, width=int(0.02 * S))
    outline_ellipse(cx, cy, 0.11, 0.04, AMB_D)
    d.ellipse([*P(cx - 0.11, cy - 0.04), *P(cx + 0.11, cy + 0.04)], fill=AMB)
    d.ellipse([*P(cx - 0.06, cy - 0.03), *P(cx - 0.02, cy - 0.01)], fill=AMB_H)

    # ---------- BODY ----------
    body_y = 0.55 + bob
    # torso
    torso = [(0.38, body_y + 0.10), (0.62, body_y + 0.10),
             (0.60, body_y - 0.12), (0.40, body_y - 0.12)]
    outline_poly(torso, MAG_D)
    d.polygon([P(x, y) for (x, y) in torso], fill=MAG)
    # belt
    belt = [(0.38, body_y + 0.02), (0.62, body_y + 0.02),
            (0.62, body_y + 0.06), (0.38, body_y + 0.06)]
    outline_poly(belt, AMB_D)
    d.polygon([P(x, y) for (x, y) in belt], fill=AMB)
    # torso highlight
    hl = [(0.42, body_y - 0.10), (0.50, body_y - 0.10),
          (0.48, body_y + 0.02), (0.40, body_y + 0.02)]
    d.polygon([P(x, y) for (x, y) in hl], fill=MAG_H)
    # torso shade
    sh = [(0.56, body_y - 0.10), (0.60, body_y - 0.10),
          (0.60, body_y + 0.02), (0.56, body_y + 0.02)]
    d.polygon([P(x, y) for (x, y) in sh], fill=MAG_D)

    # ---------- HEAD ----------
    head_y = body_y - 0.22 + nod
    hr = 0.10
    outline_ellipse(0.5, head_y, hr, hr * 1.05, CYAN_D)
    d.ellipse([*P(0.5 - hr, head_y - hr * 1.05),
               *P(0.5 + hr, head_y + hr * 1.05)], fill=CYAN)
    # visor
    visor = [(0.42, head_y - 0.02), (0.58, head_y - 0.02),
             (0.56, head_y + 0.04), (0.44, head_y + 0.04)]
    outline_poly(visor, DARK)
    d.polygon([P(x, y) for (x, y) in visor], fill=WHITE)
    # visor highlight
    d.ellipse([*P(0.45, head_y - 0.01), *P(0.50, head_y + 0.02)], fill=CYAN_H)
    # hair / cap
    cap = [(0.40, head_y - 0.10), (0.60, head_y - 0.10),
           (0.58, head_y - 0.14), (0.42, head_y - 0.14)]
    outline_poly(cap, LIME_D)
    d.polygon([P(x, y) for (x, y) in cap], fill=LIME)
    d.polygon([P(0.44, head_y - 0.13), P(0.52, head_y - 0.13),
               P(0.50, head_y - 0.10), P(0.42, head_y - 0.10)], fill=LIME_H)

    # ---------- ARMS ----------
    # shoulder positions
    slx, sly = 0.40, body_y - 0.08
    srx, sry = 0.60, body_y - 0.08

    def draw_arm(sx, sy, phase, side):
        # upper arm angle
        a1 = math.sin(2 * math.pi * t + phase) * 0.6 + 0.4
        # lower arm angle
        a2 = math.sin(2 * math.pi * t + phase + 0.8) * 0.8 - 0.3
        # upper segment
        ux = sx + math.cos(a1) * 0.10 * side
        uy = sy + math.sin(a1) * 0.10
        outline_line(sx, sy, ux, uy, 0.035, CYAN_D)
        d.line([P(sx, sy), P(ux, uy)], fill=CYAN, width=int(0.035 * S), joint="curve")
        # elbow joint
        outline_ellipse(ux, uy, 0.025, 0.025, CYAN_D)
        d.ellipse([*P(ux - 0.025, uy - 0.025), *P(ux + 0.025, uy + 0.025)], fill=CYAN_H)
        # lower segment
        lx = ux + math.cos(a2) * 0.10 * side
        ly = uy + math.sin(a2) * 0.10
        outline_line(ux, uy, lx, ly, 0.030, CYAN_D)
        d.line([P(ux, uy), P(lx, ly)], fill=CYAN, width=int(0.030 * S), joint="curve")
        # hand
        outline_ellipse(lx, ly, 0.028, 0.028, CYAN_D)
        d.ellipse([*P(lx - 0.028, ly - 0.028), *P(lx + 0.028, ly + 0.028)], fill=CYAN_H)
        # drumstick
        stick_angle = a2 + math.sin(2 * math.pi * t + phase) * 0.3
        ex = lx + math.cos(stick_angle) * 0.14 * side
        ey = ly + math.sin(stick_angle) * 0.14
        outline_line(lx, ly, ex, ey, 0.018, AMB_D)
        d.line([P(lx, ly), P(ex, ey)], fill=AMB, width=int(0.018 * S), joint="curve")
        # stick tip
        outline_ellipse(ex, ey, 0.015, 0.015, AMB_D)
        d.ellipse([*P(ex - 0.015, ey - 0.015), *P(ex + 0.015, ey + 0.015)], fill=AMB_H)
        return ex, ey

    tip_l = draw_arm(slx, sly, 0.0, -1)
    tip_r = draw_arm(srx, sry, math.pi, 1)

    # ---------- LEGS ----------
    def draw_leg(sx, sy, phase):
        a1 = math.sin(2 * math.pi * t + phase) * 0.3 + 0.2
        a2 = math.sin(2 * math.pi * t + phase + 1.0) * 0.4 - 0.1
        ux = sx + math.cos(a1) * 0.08
        uy = sy + math.sin(a1) * 0.10
        outline_line(sx, sy, ux, uy, 0.040, LIME_D)
        d.line([P(sx, sy), P(ux, uy)], fill=LIME, width=int(0.040 * S), joint="curve")
        outline_ellipse(ux, uy, 0.028, 0.028, LIME_D)
        d.ellipse([*P(ux - 0.028, uy - 0.028), *P(ux + 0.028, uy + 0.028)], fill=LIME_H)
        lx = ux + math.cos(a2) * 0.08
        ly = uy + math.sin(a2) * 0.10
        outline_line(ux, uy, lx, ly, 0.035, LIME_D)
        d.line([P(ux, uy), P(lx, ly)], fill=LIME, width=int(0.035 * S), joint="curve")
        # shoe
        outline_ellipse(lx + 0.02, ly + 0.02, 0.045, 0.025, AMB_D)
        d.ellipse([*P(lx - 0.025, ly - 0.005), *P(lx + 0.065, ly + 0.045)], fill=AMB)
        d.ellipse([*P(lx - 0.015, ly + 0.005), *P(lx + 0.035, ly + 0.025)], fill=AMB_H)

    draw_leg(0.42, body_y + 0.10, 0.5)
    draw_leg(0.58, body_y + 0.10, math.pi + 0.5)

    # ---------- SPARKLES ----------
    for i in range(5):
        ang = 2 * math.pi * t + i * 1.3
        sx = 0.5 + math.cos(ang) * 0.30
        sy = 0.45 + math.sin(ang) * 0.25
        if 0.08 < sx < 0.92 and 0.08 < sy < 0.92:
            r = 0.012 + 0.008 * math.sin(2 * math.pi * t + i)
            outline_ellipse(sx, sy, r, r, AMB_D)
            d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=WHITE)

    return img.resize((CELL, CELL), Image.LANCZOS)
