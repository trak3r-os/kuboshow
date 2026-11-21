import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon saxophonist"
TAGS = ["saxophone", "musician", "neon", "profile", "loop"]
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
    sway = math.sin(2 * math.pi * t)              # body sway
    bob = math.cos(2 * math.pi * t)               # vertical bob
    finger = math.sin(2 * math.pi * 3 * t)        # finger wiggle
    note_phase = (t + 0.0) % 1.0

    # palette
    CYAN = (60, 220, 255)
    CYAN_DARK = (10, 60, 90)
    CYAN_HI = (200, 250, 255)
    MAG = (255, 70, 200)
    MAG_DARK = (90, 20, 70)
    MAG_HI = (255, 180, 230)
    AMBER = (255, 190, 60)
    AMBER_DARK = (120, 70, 10)
    AMBER_HI = (255, 240, 170)
    LIME = (140, 255, 120)
    LIME_DARK = (40, 90, 30)
    WHITE = (255, 255, 255)

    # ---- body base position ----
    bx = 0.42 + 0.05 * sway
    by = 0.62 + 0.03 * bob

    # ---- torso (polygon) ----
    torso = [
        P(bx - 0.10, by - 0.16),
        P(bx + 0.10, by - 0.16),
        P(bx + 0.14, by + 0.10),
        P(bx - 0.12, by + 0.10),
    ]
    # outline
    d.polygon([(x + 2, y + 2) for x, y in torso], fill=CYAN_DARK)
    d.polygon(torso, fill=CYAN)
    # highlight
    d.polygon([
        P(bx - 0.06, by - 0.14),
        P(bx + 0.02, by - 0.14),
        P(bx + 0.04, by + 0.02),
        P(bx - 0.04, by + 0.02),
    ], fill=CYAN_HI)
    # belt stripe
    d.polygon([
        P(bx - 0.11, by + 0.02),
        P(bx + 0.13, by + 0.02),
        P(bx + 0.13, by + 0.06),
        P(bx - 0.11, by + 0.06),
    ], fill=MAG)

    # ---- head (profile facing right) ----
    hx = bx + 0.06
    hy = by - 0.24
    hr = 0.10
    d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], fill=CYAN_DARK)
    d.ellipse([*P(hx - hr + 0.01, hy - hr + 0.01), *P(hx + hr - 0.01, hy + hr - 0.01)], fill=CYAN)
    # highlight
    d.ellipse([*P(hx - hr * 0.6, hy - hr * 0.7), *P(hx - hr * 0.1, hy - hr * 0.2)], fill=CYAN_HI)
    # visor / eye
    d.ellipse([*P(hx + 0.02, hy - 0.03), *P(hx + 0.07, hy + 0.01)], fill=MAG_DARK)
    d.ellipse([*P(hx + 0.03, hy - 0.02), *P(hx + 0.06, hy + 0.00)], fill=MAG_HI)
    # hair tuft (secondary motion)
    hair_w = 0.04 + 0.02 * math.sin(2 * math.pi * 2 * t)
    d.polygon([
        P(hx - hr + 0.02, hy - hr + 0.02),
        P(hx - hr - hair_w, hy - hr - 0.03),
        P(hx - hr + 0.06, hy - hr + 0.05),
    ], fill=MAG)

    # ---- neck ----
    d.line([P(bx + 0.02, by - 0.16), P(hx, hy + hr * 0.8)], fill=CYAN_DARK, width=6)
    d.line([P(bx + 0.02, by - 0.16), P(hx, hy + hr * 0.8)], fill=CYAN, width=4)

    # ---- saxophone (curved golden) ----
    # body curve: a thick arc from mouth to bell
    sx = hx + 0.06
    sy = hy + 0.02
    # mouthpiece
    d.line([P(sx, sy), P(sx + 0.05, sy + 0.02)], fill=AMBER_DARK, width=8)
    d.line([P(sx, sy), P(sx + 0.05, sy + 0.02)], fill=AMBER, width=5)
    # main tube: curved arc
    arc_pts = []
    for i in range(12):
        a = i / 11.0
        ang = math.pi * 0.5 - a * math.pi * 0.9
        r = 0.16
        cx = sx + 0.03 + r * math.cos(ang) * 0.6
        cy = sy + r * math.sin(ang) * 0.9
        arc_pts.append(P(cx, cy))
    d.line(arc_pts, fill=AMBER_DARK, width=14, joint="curve")
    d.line(arc_pts, fill=AMBER, width=10, joint="curve")
    # highlight along tube
    hi_pts = []
    for i in range(12):
        a = i / 11.0
        ang = math.pi * 0.5 - a * math.pi * 0.9
        r = 0.16
        cx = sx + 0.03 + r * math.cos(ang) * 0.6 - 0.02
        cy = sy + r * math.sin(ang) * 0.9 - 0.02
        hi_pts.append(P(cx, cy))
    d.line(hi_pts, fill=AMBER_HI, width=3, joint="curve")
    # bell (flared end)
    bell_x = sx + 0.03 + 0.16 * math.cos(math.pi * 0.5 - math.pi * 0.9) * 0.6
    bell_y = sy + 0.16 * math.sin(math.pi * 0.5 - math.pi * 0.9) * 0.9
    d.ellipse([*P(bell_x - 0.06, bell_y - 0.05), *P(bell_x + 0.06, bell_y + 0.05)], fill=AMBER_DARK)
    d.ellipse([*P(bell_x - 0.05, bell_y - 0.04), *P(bell_x + 0.05, bell_y + 0.04)], fill=AMBER)
    d.ellipse([*P(bell_x - 0.03, bell_y - 0.03), *P(bell_x + 0.02, bell_y + 0.01)], fill=AMBER_HI)

    # ---- arms (forward kinematics) ----
    # upper arm from shoulder
    sh_x = bx + 0.08
    sh_y = by - 0.10
    # elbow angle varies with sway
    elbow_ang = math.pi * 0.5 + 0.4 * sway
    elbow_x = sh_x + 0.12 * math.cos(elbow_ang)
    elbow_y = sh_y + 0.12 * math.sin(elbow_ang)
    d.line([P(sh_x, sh_y), P(elbow_x, elbow_y)], fill=CYAN_DARK, width=10)
    d.line([P(sh_x, sh_y), P(elbow_x, elbow_y)], fill=CYAN, width=7)
    # forearm to sax
    hand_x = sx + 0.02 + 0.03 * finger
    hand_y = sy + 0.04 + 0.02 * finger
    d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=CYAN_DARK, width=9)
    d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=CYAN, width=6)
    # elbow joint
    d.ellipse([*P(elbow_x - 0.035, elbow_y - 0.035), *P(elbow_x + 0.035, elbow_y + 0.035)], fill=CYAN_DARK)
    d.ellipse([*P(elbow_x - 0.025, elbow_y - 0.025), *P(elbow_x + 0.025, elbow_y + 0.025)], fill=CYAN_HI)
    # hand
    d.ellipse([*P(hand_x - 0.03, hand_y - 0.03), *P(hand_x + 0.03, hand_y + 0.03)], fill=MAG_DARK)
    d.ellipse([*P(hand_x - 0.025, hand_y - 0.025), *P(hand_x + 0.025, hand_y + 0.025)], fill=MAG)

    # ---- legs ----
    hip_x = bx
    hip_y = by + 0.10
    # left leg
    knee_ang = math.pi * 0.5 + 0.3 * sway
    knee_x = hip_x - 0.06 + 0.10 * math.cos(knee_ang)
    knee_y = hip_y + 0.10 * math.sin(knee_ang)
    d.line([P(hip_x - 0.04, hip_y), P(knee_x, knee_y)], fill=CYAN_DARK, width=9)
    d.line([P(hip_x - 0.04, hip_y), P(knee_x, knee_y)], fill=CYAN, width=6)
    foot_x = knee_x - 0.02
    foot_y = knee_y + 0.10
    d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=CYAN_DARK, width=8)
    d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=CYAN, width=5)
    # shoe
    d.ellipse([*P(foot_x - 0.05, foot_y - 0.02), *P(foot_x + 0.05, foot_y + 0.03)], fill=MAG_DARK)
    d.ellipse([*P(foot_x - 0.04, foot_y - 0.01), *P(foot_x + 0.04, foot_y + 0.02)], fill=MAG)

    # right leg
    knee_ang2 = math.pi * 0.5 - 0.3 * sway
    knee_x2 = hip_x + 0.06 + 0.10 * math.cos(knee_ang2)
    knee_y2 = hip_y + 0.10 * math.sin(knee_ang2)
    d.line([P(hip_x + 0.04, hip_y), P(knee_x2, knee_y2)], fill=CYAN_DARK, width=9)
    d.line([P(hip_x + 0.04, hip_y), P(knee_x2, knee_y2)], fill=CYAN, width=6)
    foot_x2 = knee_x2 + 0.02
    foot_y2 = knee_y2 + 0.10
    d.line([P(knee_x2, knee_y2), P(foot_x2, foot_y2)], fill=CYAN_DARK, width=8)
    d.line([P(knee_x2, knee_y2), P(foot_x2, foot_y2)], fill=CYAN, width=5)
    d.ellipse([*P(foot_x2 - 0.05, foot_y2 - 0.02), *P(foot_x2 + 0.05, foot_y2 + 0.03)], fill=MAG_DARK)
    d.ellipse([*P(foot_x2 - 0.04, foot_y2 - 0.01), *P(foot_x2 + 0.04, foot_y2 + 0.02)], fill=MAG)

    # ---- musical notes floating up and fading ----
    for i in range(4):
        phase = (note_phase + i * 0.25) % 1.0
        nx = 0.55 + 0.10 * math.sin(2 * math.pi * (t + i * 0.3))
        ny = 0.30 - phase * 0.18
        alpha = int(255 * (1.0 - phase) * 0.8)
        if alpha > 0:
            # note head
            d.ellipse([*P(nx - 0.025, ny - 0.02), *P(nx + 0.025, ny + 0.02)], fill=(LIME[0], LIME[1], LIME[2], alpha))
            # stem
            d.line([P(nx + 0.02, ny - 0.02), P(nx + 0.02, ny - 0.10)], fill=(LIME[0], LIME[1], LIME[2], alpha), width=3)
            # flag
            d.line([P(nx + 0.02, ny - 0.10), P(nx + 0.06, ny - 0.08)], fill=(LIME[0], LIME[1], LIME[2], alpha), width=3)

    # ---- sparkles (secondary motion) ----
    for i in range(3):
        sp = math.sin(2 * math.pi * (t + i * 0.33))
        sx2 = 0.30 + 0.08 * sp
        sy2 = 0.40 + 0.06 * math.cos(2 * math.pi * (t + i * 0.5))
        r = 0.012 + 0.008 * abs(sp)
        d.ellipse([*P(sx2 - r, sy2 - r), *P(sx2 + r, sy2 + r)], fill=(WHITE[0], WHITE[1], WHITE[2], 180))

    return img.resize((CELL, CELL), Image.LANCZOS)
