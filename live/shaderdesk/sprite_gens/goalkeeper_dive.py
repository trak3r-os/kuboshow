import math
import random
from PIL import Image, ImageDraw

TITLE = "Goalkeeper ready stance"
TAGS = ["goalkeeper", "sports", "neon", "loop"]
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
    sway = math.sin(2 * math.pi * t)                 # side-to-side sway
    bob = math.sin(2 * math.pi * 2 * t)              # body bob (2 cycles)
    jump = max(0.0, math.sin(2 * math.pi * 2 * t))   # small jump
    arm_swing = math.sin(2 * math.pi * t + 0.6)
    glove_wave = math.sin(2 * math.pi * 3 * t)

    cx = 0.5 + 0.055 * sway
    cy = 0.62 - 0.045 * bob - 0.05 * jump

    # palette
    CYAN = (60, 220, 255)
    CYAN_DARK = (10, 60, 90)
    CYAN_HI = (180, 245, 255)
    MAGENTA = (255, 70, 200)
    MAGENTA_DARK = (90, 20, 70)
    MAGENTA_HI = (255, 180, 230)
    AMBER = (255, 190, 60)
    AMBER_DARK = (110, 60, 10)
    AMBER_HI = (255, 230, 150)
    LIME = (140, 255, 120)
    LIME_DARK = (40, 90, 30)
    LIME_HI = (210, 255, 190)
    WHITE = (245, 245, 255)

    def outline_ellipse(x0, y0, x1, y1, fill):
        d.ellipse([*P(x0 - 0.012, y0 - 0.012), *P(x1 + 0.012, y1 + 0.012)], fill=fill)

    def outline_poly(pts, fill):
        # slightly expanded polygon for outline
        cx0 = sum(p[0] for p in pts) / len(pts)
        cy0 = sum(p[1] for p in pts) / len(pts)
        exp = []
        for (x, y) in pts:
            dx = x - cx0
            dy = y - cy0
            L = math.hypot(dx, dy) or 1.0
            exp.append((x + dx / L * 0.012, y + dy / L * 0.012))
        d.polygon([P(x, y) for (x, y) in exp], fill=fill)

    def outline_line(a, b, w, fill):
        d.line([P(*a), P(*b)], fill=fill, width=int(w * S + 4), joint="curve")

    # ---- LEGS (behind torso) ----
    # hips
    hip_y = cy + 0.16
    hip_l = (cx - 0.075, hip_y)
    hip_r = (cx + 0.075, hip_y)

    # knees with slight sway
    knee_l = (cx - 0.10 + 0.02 * sway, cy + 0.30)
    knee_r = (cx + 0.10 + 0.02 * sway, cy + 0.30)

    # feet
    foot_l = (cx - 0.11 + 0.03 * sway, cy + 0.42)
    foot_r = (cx + 0.11 + 0.03 * sway, cy + 0.42)

    # leg outlines
    outline_line(hip_l, knee_l, 0.055, CYAN_DARK)
    outline_line(knee_l, foot_l, 0.055, CYAN_DARK)
    outline_line(hip_r, knee_r, 0.055, CYAN_DARK)
    outline_line(knee_r, foot_r, 0.055, CYAN_DARK)

    # leg fills
    d.line([P(*hip_l), P(*knee_l)], fill=CYAN, width=int(0.055 * S), joint="curve")
    d.line([P(*knee_l), P(*foot_l)], fill=CYAN, width=int(0.055 * S), joint="curve")
    d.line([P(*hip_r), P(*knee_r)], fill=CYAN, width=int(0.055 * S), joint="curve")
    d.line([P(*knee_r), P(*foot_r)], fill=CYAN, width=int(0.055 * S), joint="curve")

    # knee joints
    for k in (knee_l, knee_r):
        outline_ellipse(k[0] - 0.035, k[1] - 0.035, k[0] + 0.035, k[1] + 0.035, CYAN_DARK)
        d.ellipse([*P(k[0] - 0.03, k[1] - 0.03), *P(k[0] + 0.03, k[1] + 0.03)], fill=CYAN_HI)

    # shoes
    for f in (foot_l, foot_r):
        outline_ellipse(f[0] - 0.065, f[1] - 0.035, f[0] + 0.065, f[1] + 0.035, MAGENTA_DARK)
        d.ellipse([*P(f[0] - 0.06, f[1] - 0.03), *P(f[0] + 0.06, f[1] + 0.03)], fill=MAGENTA)
        d.ellipse([*P(f[0] - 0.05, f[1] - 0.025), *P(f[0] - 0.01, f[1] - 0.005)], fill=MAGENTA_HI)

    # ---- TORSO ----
    torso_pts = [
        (cx - 0.13, cy - 0.10),
        (cx + 0.13, cy - 0.10),
        (cx + 0.15, cy + 0.16),
        (cx - 0.15, cy + 0.16),
    ]
    outline_poly(torso_pts, AMBER_DARK)
    d.polygon([P(x, y) for (x, y) in torso_pts], fill=AMBER)

    # torso highlight (upper-left)
    hi_pts = [
        (cx - 0.11, cy - 0.08),
        (cx - 0.02, cy - 0.08),
        (cx - 0.04, cy + 0.10),
        (cx - 0.12, cy + 0.10),
    ]
    d.polygon([P(x, y) for (x, y) in hi_pts], fill=AMBER_HI)

    # torso shade (right)
    sh_pts = [
        (cx + 0.06, cy - 0.08),
        (cx + 0.13, cy - 0.08),
        (cx + 0.14, cy + 0.14),
        (cx + 0.07, cy + 0.14),
    ]
    d.polygon([P(x, y) for (x, y) in sh_pts], fill=(200, 130, 30))

    # belt / stripe
    belt_y = cy + 0.10
    d.line([P(cx - 0.15, belt_y), P(cx + 0.15, belt_y)], fill=MAGENTA_DARK, width=int(0.03 * S))
    d.line([P(cx - 0.14, belt_y), P(cx + 0.14, belt_y)], fill=MAGENTA, width=int(0.022 * S))

    # chest stripe
    d.line([P(cx - 0.10, cy - 0.02), P(cx + 0.10, cy - 0.02)], fill=LIME_DARK, width=int(0.018 * S))
    d.line([P(cx - 0.09, cy - 0.02), P(cx + 0.09, cy - 0.02)], fill=LIME, width=int(0.012 * S))

    # ---- ARMS (wide open) ----
    shoulder_l = (cx - 0.14, cy - 0.06)
    shoulder_r = (cx + 0.14, cy - 0.06)

    # upper arm angles: wide outward
    a_l = math.pi * 0.85 + 0.15 * arm_swing
    a_r = math.pi * 1.15 - 0.15 * arm_swing

    elbow_l = (shoulder_l[0] + 0.16 * math.cos(a_l), shoulder_l[1] + 0.16 * math.sin(a_l))
    elbow_r = (shoulder_r[0] + 0.16 * math.cos(a_r), shoulder_r[1] + 0.16 * math.sin(a_r))

    # lower arm angles: forward/up
    b_l = math.pi * 0.55 + 0.20 * arm_swing
    b_r = math.pi * 1.45 - 0.20 * arm_swing

    hand_l = (elbow_l[0] + 0.14 * math.cos(b_l), elbow_l[1] + 0.14 * math.sin(b_l))
    hand_r = (elbow_r[0] + 0.14 * math.cos(b_r), elbow_r[1] + 0.14 * math.sin(b_r))

    # arm outlines
    outline_line(shoulder_l, elbow_l, 0.05, CYAN_DARK)
    outline_line(elbow_l, hand_l, 0.05, CYAN_DARK)
    outline_line(shoulder_r, elbow_r, 0.05, CYAN_DARK)
    outline_line(elbow_r, hand_r, 0.05, CYAN_DARK)

    # arm fills
    d.line([P(*shoulder_l), P(*elbow_l)], fill=CYAN, width=int(0.05 * S), joint="curve")
    d.line([P(*elbow_l), P(*hand_l)], fill=CYAN, width=int(0.05 * S), joint="curve")
    d.line([P(*shoulder_r), P(*elbow_r)], fill=CYAN, width=int(0.05 * S), joint="curve")
    d.line([P(*elbow_r), P(*hand_r)], fill=CYAN, width=int(0.05 * S), joint="curve")

    # elbow joints
    for e in (elbow_l, elbow_r):
        outline_ellipse(e[0] - 0.03, e[1] - 0.03, e[0] + 0.03, e[1] + 0.03, CYAN_DARK)
        d.ellipse([*P(e[0] - 0.025, e[1] - 0.025), *P(e[0] + 0.025, e[1] + 0.025)], fill=CYAN_HI)

    # ---- GLOVES ----
    for h, side in ((hand_l, -1), (hand_r, 1)):
        gx = h[0] + side * 0.02
        gy = h[1] + 0.01 * glove_wave
        outline_ellipse(gx - 0.055, gy - 0.055, gx + 0.055, gy + 0.055, MAGENTA_DARK)
        d.ellipse([*P(gx - 0.05, gy - 0.05), *P(gx + 0.05, gy + 0.05)], fill=MAGENTA)
        d.ellipse([*P(gx - 0.04, gy - 0.04), *P(gx - 0.01, gy - 0.01)], fill=MAGENTA_HI)
        # glove fingers
        for i in range(3):
            fx = gx + side * (0.03 + i * 0.015)
            fy = gy - 0.04 + i * 0.02
            d.ellipse([*P(fx - 0.012, fy - 0.012), *P(fx + 0.012, fy + 0.012)], fill=MAGENTA_HI)

    # ---- HEAD ----
    head_cx = cx + 0.01 * sway
    head_cy = cy - 0.22 - 0.02 * bob
    head_r = 0.10

    outline_ellipse(head_cx - head_r, head_cy - head_r, head_cx + head_r, head_cy + head_r, CYAN_DARK)
    d.ellipse([*P(head_cx - head_r, head_cy - head_r), *P(head_cx + head_r, head_cy + head_r)], fill=CYAN)

    # head highlight
    d.ellipse([*P(head_cx - 0.06, head_cy - 0.07), *P(head_cx - 0.01, head_cy - 0.02)], fill=CYAN_HI)

    # visor / face mask (amber)
    visor_pts = [
        (head_cx - 0.07, head_cy - 0.02),
        (head_cx + 0.07, head_cy - 0.02),
        (head_cx + 0.05, head_cy + 0.05),
        (head_cx - 0.05, head_cy + 0.05),
    ]
    outline_poly(visor_pts, AMBER_DARK)
    d.polygon([P(x, y) for (x, y) in visor_pts], fill=AMBER)
    d.polygon([P(head_cx - 0.05, head_cy - 0.01), P(head_cx - 0.01, head_cy - 0.01),
               P(head_cx - 0.02, head_cy + 0.03), P(head_cx - 0.05, head_cy + 0.03)], fill=AMBER_HI)

    # eyes (white dots)
    d.ellipse([*P(head_cx - 0.035, head_cy + 0.005), *P(head_cx - 0.015, head_cy + 0.025)], fill=WHITE)
    d.ellipse([*P(head_cx + 0.015, head_cy + 0.005), *P(head_cx + 0.035, head_cy + 0.025)], fill=WHITE)

    # hair / cap (lime)
    cap_pts = [
        (head_cx - 0.10, head_cy - 0.06),
        (head_cx + 0.10, head_cy - 0.06),
        (head_cx + 0.08, head_cy - 0.14),
        (head_cx - 0.08, head_cy - 0.14),
    ]
    outline_poly(cap_pts, LIME_DARK)
    d.polygon([P(x, y) for (x, y) in cap_pts], fill=LIME)
    d.polygon([P(head_cx - 0.07, head_cy - 0.10), P(head_cx - 0.02, head_cy - 0.10),
               P(head_cx - 0.03, head_cy - 0.13), P(head_cx - 0.07, head_cy - 0.13)], fill=LIME_HI)

    # ---- SPARKLES (periodic) ----
    for i in range(4):
        phase = 2 * math.pi * (i * 0.25 + t)
        sx = cx + 0.22 * math.cos(phase)
        sy = cy - 0.10 + 0.18 * math.sin(phase)
        if 0.08 < sx < 0.92 and 0.08 < sy < 0.92:
            r = 0.012 + 0.006 * math.sin(2 * math.pi * t + i)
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
