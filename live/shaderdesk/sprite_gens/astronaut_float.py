import math
import random
from PIL import Image, ImageDraw

TITLE = "Floating astronaut"
TAGS = ["astronaut", "space", "neon", "loop", "vj"]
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
    bob = math.sin(2 * math.pi * t) * 0.035
    tumble = math.sin(2 * math.pi * t + 0.6) * 0.10
    sway = math.cos(2 * math.pi * t) * 0.05

    # palette
    CYAN = (60, 220, 255)
    CYAN_D = (10, 70, 110)
    CYAN_H = (200, 250, 255)
    MAG = (255, 70, 200)
    MAG_D = (110, 20, 80)
    MAG_H = (255, 180, 230)
    AMB = (255, 190, 60)
    AMB_D = (120, 70, 10)
    AMB_H = (255, 230, 150)
    LIME = (140, 255, 120)
    LIME_D = (40, 110, 30)
    WHITE = (255, 255, 255)

    # center of body
    cx = 0.5 + sway * 0.5
    cy = 0.52 + bob

    def rot(px, py, ang):
        # rotate around (cx, cy)
        dx = px - cx
        dy = py - cy
        c = math.cos(ang)
        s = math.sin(ang)
        return (cx + dx * c - dy * s, cy + dx * s + dy * c)

    # ---------- torso ----------
    torso_pts = [
        (cx - 0.13, cy - 0.10),
        (cx + 0.13, cy - 0.10),
        (cx + 0.16, cy + 0.14),
        (cx - 0.16, cy + 0.14),
    ]
    torso_pts = [rot(x, y, tumble) for x, y in torso_pts]

    # outline
    d.polygon([P(x, y) for x, y in torso_pts], fill=MAG_D)
    # base
    d.polygon([P(x, y) for x, y in torso_pts], fill=MAG)
    # highlight (upper-left)
    hl = [
        (cx - 0.10, cy - 0.08),
        (cx + 0.02, cy - 0.08),
        (cx + 0.05, cy + 0.06),
        (cx - 0.12, cy + 0.06),
    ]
    hl = [rot(x, y, tumble) for x, y in hl]
    d.polygon([P(x, y) for x, y in hl], fill=MAG_H)
    # shade (lower-right)
    sh = [
        (cx + 0.04, cy - 0.02),
        (cx + 0.14, cy - 0.02),
        (cx + 0.15, cy + 0.12),
        (cx + 0.05, cy + 0.12),
    ]
    sh = [rot(x, y, tumble) for x, y in sh]
    d.polygon([P(x, y) for x, y in sh], fill=MAG_D)

    # belt / stripe
    belt = [
        (cx - 0.15, cy + 0.02),
        (cx + 0.15, cy + 0.02),
        (cx + 0.15, cy + 0.06),
        (cx - 0.15, cy + 0.06),
    ]
    belt = [rot(x, y, tumble) for x, y in belt]
    d.polygon([P(x, y) for x, y in belt], fill=AMB_D)
    d.polygon([P(x, y) for x, y in belt], fill=AMB)

    # ---------- head / helmet ----------
    hx = cx + 0.02
    hy = cy - 0.22
    hr = 0.14

    # helmet outline
    d.ellipse([*P(hx - hr - 0.012, hy - hr - 0.012), *P(hx + hr + 0.012, hy + hr + 0.012)], fill=CYAN_D)
    # helmet base
    d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], fill=CYAN)
    # helmet highlight
    d.ellipse([*P(hx - hr * 0.75, hy - hr * 0.75), *P(hx - hr * 0.15, hy - hr * 0.25)], fill=CYAN_H)
    # visor
    vx = hx + 0.02
    vy = hy + 0.01
    d.ellipse([*P(vx - 0.075, vy - 0.055), *P(vx + 0.075, vy + 0.055)], fill=(20, 40, 60, 255))
    d.ellipse([*P(vx - 0.055, vy - 0.040), *P(vx + 0.055, vy + 0.040)], fill=(80, 160, 200, 255))
    # visor glint
    d.ellipse([*P(vx - 0.045, vy - 0.030), *P(vx - 0.015, vy - 0.005)], fill=WHITE)
    # helmet rim
    d.ellipse([*P(hx - hr, hy - hr), *P(hx + hr, hy + hr)], outline=CYAN_D, width=int(S * 0.008))

    # ---------- arms ----------
    def limb(shoulder, angle1, angle2, length1, length2, color, dark, light):
        # upper segment
        ex = shoulder[0] + math.cos(angle1) * length1
        ey = shoulder[1] + math.sin(angle1) * length1
        # lower segment
        fx = ex + math.cos(angle2) * length2
        fy = ey + math.sin(angle2) * length2

        # outline lines
        d.line([P(*shoulder), P(ex, ey)], fill=dark, width=int(S * 0.055), joint="curve")
        d.line([P(ex, ey), P(fx, fy)], fill=dark, width=int(S * 0.050), joint="curve")
        # base
        d.line([P(*shoulder), P(ex, ey)], fill=color, width=int(S * 0.040), joint="curve")
        d.line([P(ex, ey), P(fx, fy)], fill=color, width=int(S * 0.035), joint="curve")
        # highlight
        d.line([P(*shoulder), P(ex, ey)], fill=light, width=int(S * 0.012), joint="curve")
        # joints
        d.ellipse([*P(ex - 0.022, ey - 0.022), *P(ex + 0.022, ey + 0.022)], fill=dark)
        d.ellipse([*P(ex - 0.016, ey - 0.016), *P(ex + 0.016, ey + 0.016)], fill=color)
        # hand
        d.ellipse([*P(fx - 0.028, fy - 0.028), *P(fx + 0.028, fy + 0.028)], fill=dark)
        d.ellipse([*P(fx - 0.020, fy - 0.020), *P(fx + 0.020, fy + 0.020)], fill=color)
        d.ellipse([*P(fx - 0.012, fy - 0.012), *P(fx + 0.012, fy + 0.012)], fill=light)
        return fx, fy

    # left arm (viewer's left)
    la = math.sin(2 * math.pi * t) * 0.35
    lb = math.sin(2 * math.pi * t + 1.2) * 0.30
    limb((cx - 0.14, cy - 0.06), math.pi + la, math.pi + lb, 0.13, 0.12, CYAN, CYAN_D, CYAN_H)

    # right arm
    ra = math.sin(2 * math.pi * t + math.pi) * 0.35
    rb = math.sin(2 * math.pi * t + math.pi + 1.2) * 0.30
    limb((cx + 0.14, cy - 0.06), ra, rb, 0.13, 0.12, CYAN, CYAN_D, CYAN_H)

    # ---------- legs ----------
    def leg(hip, angle1, angle2, length1, length2):
        ex = hip[0] + math.cos(angle1) * length1
        ey = hip[1] + math.sin(angle1) * length1
        fx = ex + math.cos(angle2) * length2
        fy = ey + math.sin(angle2) * length2

        d.line([P(*hip), P(ex, ey)], fill=LIME_D, width=int(S * 0.055), joint="curve")
        d.line([P(ex, ey), P(fx, fy)], fill=LIME_D, width=int(S * 0.050), joint="curve")
        d.line([P(*hip), P(ex, ey)], fill=LIME, width=int(S * 0.040), joint="curve")
        d.line([P(ex, ey), P(fx, fy)], fill=LIME, width=int(S * 0.035), joint="curve")
        d.line([P(*hip), P(ex, ey)], fill=(200, 255, 180), width=int(S * 0.012), joint="curve")
        d.ellipse([*P(ex - 0.022, ey - 0.022), *P(ex + 0.022, ey + 0.022)], fill=LIME_D)
        d.ellipse([*P(ex - 0.016, ey - 0.016), *P(ex + 0.016, ey + 0.016)], fill=LIME)
        # boot
        d.ellipse([*P(fx - 0.035, fy - 0.030), *P(fx + 0.035, fy + 0.030)], fill=AMB_D)
        d.ellipse([*P(fx - 0.028, fy - 0.024), *P(fx + 0.028, fy + 0.024)], fill=AMB)
        d.ellipse([*P(fx - 0.018, fy - 0.016), *P(fx + 0.018, fy + 0.016)], fill=AMB_H)

    lla = math.sin(2 * math.pi * t + 0.5) * 0.25
    llb = math.sin(2 * math.pi * t + 1.5) * 0.20
    leg((cx - 0.08, cy + 0.14), math.pi / 2 + lla, math.pi / 2 + llb, 0.12, 0.11)

    rla = math.sin(2 * math.pi * t + math.pi + 0.5) * 0.25
    rlb = math.sin(2 * math.pi * t + math.pi + 1.5) * 0.20
    leg((cx + 0.08, cy + 0.14), math.pi / 2 + rla, math.pi / 2 + rlb, 0.12, 0.11)

    # ---------- backpack ----------
    bp = [
        (cx - 0.10, cy - 0.05),
        (cx - 0.16, cy - 0.02),
        (cx - 0.16, cy + 0.10),
        (cx - 0.10, cy + 0.12),
    ]
    bp = [rot(x, y, tumble) for x, y in bp]
    d.polygon([P(x, y) for x, y in bp], fill=AMB_D)
    d.polygon([P(x, y) for x, y in bp], fill=AMB)
    d.polygon([P(cx - 0.12, cy - 0.02), P(cx - 0.14, cy + 0.02), P(cx - 0.14, cy + 0.08), P(cx - 0.12, cy + 0.08)], fill=AMB_H)

    # ---------- stars / sparkles ----------
    for i in range(6):
        phase = i * (2 * math.pi / 6)
        sx = 0.5 + math.cos(phase + 2 * math.pi * t) * 0.30
        sy = 0.5 + math.sin(phase + 2 * math.pi * t) * 0.28
        tw = 0.5 + 0.5 * math.sin(2 * math.pi * t + i)
        r = 0.012 + 0.008 * tw
        col = WHITE if i % 2 == 0 else AMB_H
        d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=col)
        # tiny cross sparkle
        d.line([P(sx - r * 1.6, sy), P(sx + r * 1.6, sy)], fill=col, width=int(S * 0.006))
        d.line([P(sx, sy - r * 1.6), P(sx, sy + r * 1.6)], fill=col, width=int(S * 0.006))

    return img.resize((CELL, CELL), Image.LANCZOS)
