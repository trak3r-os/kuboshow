import math
import random
from PIL import Image, ImageDraw

TITLE = "Rock guitarist"
TAGS = ["music", "guitar", "rock", "character", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def _poly(d, pts, fill):
    d.polygon([(float(x), float(y)) for x, y in pts], fill=fill)


def _ell(d, cx, cy, rx, ry, fill):
    d.ellipse([float(cx - rx), float(cy - ry), float(cx + rx), float(cy + ry)], fill=fill)


def _line(d, pts, fill, w):
    d.line([(float(x), float(y)) for x, y in pts], fill=fill, width=int(w), joint="curve")


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic quantities
    bob = math.sin(2 * math.pi * t)
    bob2 = math.sin(2 * math.pi * 2 * t)
    headbang = math.sin(2 * math.pi * 3 * t)
    strum = math.sin(2 * math.pi * 4 * t)
    strum2 = math.cos(2 * math.pi * 4 * t)
    legswing = math.sin(2 * math.pi * 2 * t)
    hairwave = math.sin(2 * math.pi * 3 * t + 0.6)

    # palette
    CYAN = (60, 220, 255, 255)
    CYAN_D = (10, 60, 90, 255)
    CYAN_H = (180, 245, 255, 255)
    MAG = (255, 60, 200, 255)
    MAG_D = (90, 10, 60, 255)
    MAG_H = (255, 170, 230, 255)
    AMB = (255, 190, 60, 255)
    AMB_D = (110, 60, 10, 255)
    AMB_H = (255, 230, 150, 255)
    LIME = (140, 255, 90, 255)
    LIME_D = (40, 90, 20, 255)
    LIME_H = (200, 255, 160, 255)
    WHITE = (255, 255, 255, 255)
    DARK = (20, 20, 30, 255)

    # ---- body base position ----
    bx = 0.50
    by = 0.58 + 0.035 * bob

    # ---- LEGS (wide stance) ----
    # left leg (back)
    lx1 = bx - 0.10
    ly1 = by + 0.10
    lx2 = bx - 0.20 + 0.03 * legswing
    ly2 = by + 0.28
    # right leg (front)
    rx1 = bx + 0.10
    ry1 = by + 0.10
    rx2 = bx + 0.22 - 0.03 * legswing
    ry2 = by + 0.28

    # outlines for legs
    _line(d, [P(lx1, ly1), P(lx2, ly2)], CYAN_D, 0.075 * S)
    _line(d, [P(rx1, ry1), P(rx2, ry2)], CYAN_D, 0.075 * S)
    # fills
    _line(d, [P(lx1, ly1), P(lx2, ly2)], CYAN, 0.055 * S)
    _line(d, [P(rx1, ry1), P(rx2, ry2)], CYAN, 0.055 * S)
    # highlights
    _line(d, [P(lx1 - 0.02, ly1), P(lx2 - 0.02, ly2)], CYAN_H, 0.018 * S)
    _line(d, [P(rx1 - 0.02, ry1), P(rx2 - 0.02, ry2)], CYAN_H, 0.018 * S)

    # shoes
    _ell(d, lx2, ly2 + 0.02, 0.055, 0.035, MAG_D)
    _ell(d, lx2 - 0.01, ly2 + 0.01, 0.045, 0.028, MAG)
    _ell(d, rx2, ry2 + 0.02, 0.055, 0.035, MAG_D)
    _ell(d, rx2 - 0.01, ry2 + 0.01, 0.045, 0.028, MAG)

    # ---- TORSO ----
    torso_pts = [
        (bx - 0.13, by - 0.12),
        (bx + 0.13, by - 0.12),
        (bx + 0.16, by + 0.10),
        (bx - 0.16, by + 0.10),
    ]
    # outline
    _poly(d, [(x * S, y * S) for x, y in torso_pts], MAG_D)
    # base
    _poly(d, [(x * S, y * S) for x, y in torso_pts], MAG)
    # highlight (upper-left)
    hl_pts = [
        (bx - 0.10, by - 0.10),
        (bx + 0.02, by - 0.10),
        (bx + 0.05, by + 0.02),
        (bx - 0.12, by + 0.02),
    ]
    _poly(d, [(x * S, y * S) for x, y in hl_pts], MAG_H)
    # shade (lower-right)
    sh_pts = [
        (bx + 0.05, by - 0.02),
        (bx + 0.14, by - 0.02),
        (bx + 0.15, by + 0.08),
        (bx + 0.04, by + 0.08),
    ]
    _poly(d, [(x * S, y * S) for x, y in sh_pts], MAG_D)

    # belt / stripe
    _line(d, [P(bx - 0.15, by + 0.06), P(bx + 0.15, by + 0.06)], AMB_D, 0.035 * S)
    _line(d, [P(bx - 0.15, by + 0.06), P(bx + 0.15, by + 0.06)], AMB, 0.022 * S)

    # ---- HEAD (banging) ----
    hx = bx + 0.02
    hy = by - 0.22 + 0.05 * headbang
    hr = 0.10
    # neck
    _line(d, [P(bx, by - 0.12), P(hx, hy + hr * 0.6)], MAG_D, 0.06 * S)
    _line(d, [P(bx, by - 0.12), P(hx, hy + hr * 0.6)], MAG, 0.04 * S)

    # head outline
    _ell(d, hx, hy, hr + 0.012, hr + 0.012, DARK)
    # head base
    _ell(d, hx, hy, hr, hr, AMB)
    # highlight
    _ell(d, hx - 0.035, hy - 0.035, hr * 0.55, hr * 0.55, AMB_H)
    # shade
    _ell(d, hx + 0.04, hy + 0.04, hr * 0.45, hr * 0.45, AMB_D)

    # hair (spiky, waving)
    hair_pts = []
    for i in range(7):
        a = math.pi * 0.9 + i * 0.25
        r = hr * (1.15 + 0.12 * math.sin(hairwave + i))
        hair_pts.append((hx + math.cos(a) * r, hy - math.sin(a) * r))
    _poly(d, [(x * S, y * S) for x, y in hair_pts], LIME_D)
    hair_pts2 = []
    for i in range(7):
        a = math.pi * 0.9 + i * 0.25
        r = hr * (1.05 + 0.10 * math.sin(hairwave + i))
        hair_pts2.append((hx + math.cos(a) * r, hy - math.sin(a) * r))
    _poly(d, [(x * S, y * S) for x, y in hair_pts2], LIME)

    # face details (visor / sunglasses)
    _line(d, [P(hx - 0.06, hy - 0.02), P(hx + 0.04, hy - 0.02)], DARK, 0.025 * S)
    _ell(d, hx - 0.05, hy - 0.02, 0.025, 0.018, CYAN)
    _ell(d, hx + 0.02, hy - 0.02, 0.025, 0.018, CYAN)
    # mouth
    _line(d, [P(hx - 0.03, hy + 0.05), P(hx + 0.03, hy + 0.05)], DARK, 0.015 * S)

    # ---- GUITAR (large electric) ----
    # guitar body center
    gx = bx - 0.18
    gy = by + 0.02
    # rotate slightly with strum
    ang = 0.15 * strum

    def rot(px, py, cx, cy, a):
        dx = px - cx
        dy = py - cy
        return (cx + dx * math.cos(a) - dy * math.sin(a),
                cy + dx * math.sin(a) + dy * math.cos(a))

    # guitar body outline
    body_pts = [
        rot(gx - 0.14, gy - 0.10, gx, gy, ang),
        rot(gx + 0.10, gy - 0.12, gx, gy, ang),
        rot(gx + 0.14, gy + 0.02, gx, gy, ang),
        rot(gx + 0.08, gy + 0.14, gx, gy, ang),
        rot(gx - 0.12, gy + 0.12, gx, gy, ang),
    ]
    _poly(d, [(x * S, y * S) for x, y in body_pts], CYAN_D)
    _poly(d, [(x * S, y * S) for x, y in body_pts], CYAN)
    # highlight
    hl_body = [
        rot(gx - 0.10, gy - 0.08, gx, gy, ang),
        rot(gx + 0.02, gy - 0.10, gx, gy, ang),
        rot(gx + 0.04, gy - 0.02, gx, gy, ang),
        rot(gx - 0.08, gy - 0.02, gx, gy, ang),
    ]
    _poly(d, [(x * S, y * S) for x, y in hl_body], CYAN_H)
    # shade
    sh_body = [
        rot(gx + 0.04, gy + 0.02, gx, gy, ang),
        rot(gx + 0.12, gy + 0.02, gx, gy, ang),
        rot(gx + 0.10, gy + 0.10, gx, gy, ang),
        rot(gx + 0.02, gy + 0.10, gx, gy, ang),
    ]
    _poly(d, [(x * S, y * S) for x, y in sh_body], CYAN_D)

    # guitar neck
    neck_start = rot(gx + 0.10, gy - 0.06, gx, gy, ang)
    neck_end = rot(gx + 0.32, gy - 0.22, gx, gy, ang)
    _line(d, [P(*neck_start), P(*neck_end)], AMB_D, 0.045 * S)
    _line(d, [P(*neck_start), P(*neck_end)], AMB, 0.03 * S)
    _line(d, [P(neck_start[0] - 0.01, neck_start[1] - 0.01),
              P(neck_end[0] - 0.01, neck_end[1] - 0.01)], AMB_H, 0.012 * S)

    # headstock
    hs = rot(gx + 0.36, gy - 0.26, gx, gy, ang)
    _ell(d, hs[0], hs[1], 0.05, 0.035, AMB_D)
    _ell(d, hs[0] - 0.01, hs[1] - 0.01, 0.04, 0.028, AMB)

    # strings
    for i in range(4):
        s1 = rot(gx + 0.12, gy - 0.04 + i * 0.015, gx, gy, ang)
        s2 = rot(gx + 0.34, gy - 0.20 + i * 0.015, gx, gy, ang)
        _line(d, [P(*s1), P(*s2)], WHITE, 0.006 * S)

    # ---- STRUMMING ARM (fast) ----
    # shoulder
    sx = bx - 0.02
    sy = by - 0.10
    # elbow
    ex = bx - 0.12 + 0.06 * strum
    ey = by + 0.02 + 0.05 * strum2
    # hand near guitar body
    hndx = gx + 0.02 + 0.04 * strum
    hndy = gy - 0.02 + 0.04 * strum2

    # arm outline
    _line(d, [P(sx, sy), P(ex, ey)], MAG_D, 0.065 * S)
    _line(d, [P(ex, ey), P(hndx, hndy)], MAG_D, 0.055 * S)
    # arm fill
    _line(d, [P(sx, sy), P(ex, ey)], MAG, 0.045 * S)
    _line(d, [P(ex, ey), P(hndx, hndy)], MAG, 0.038 * S)
    # highlight
    _line(d, [P(sx - 0.02, sy - 0.02), P(ex - 0.02, ey - 0.02)], MAG_H, 0.015 * S)
    _line(d, [P(ex - 0.02, ey - 0.02), P(hndx - 0.02, hndy - 0.02)], MAG_H, 0.012 * S)

    # elbow joint
    _ell(d, ex, ey, 0.035, 0.035, MAG_D)
    _ell(d, ex - 0.01, ey - 0.01, 0.025, 0.025, MAG)

    # hand
    _ell(d, hndx, hndy, 0.035, 0.030, MAG_D)
    _ell(d, hndx - 0.01, hndy - 0.01, 0.025, 0.022, MAG)

    # ---- OTHER ARM (holding neck) ----
    sx2 = bx + 0.06
    sy2 = by - 0.10
    ex2 = bx + 0.12
    ey2 = by - 0.02
    hndx2 = neck_start[0] + 0.02
    hndy2 = neck_start[1] + 0.02

    _line(d, [P(sx2, sy2), P(ex2, ey2)], MAG_D, 0.06 * S)
    _line(d, [P(ex2, ey2), P(hndx2, hndy2)], MAG_D, 0.05 * S)
    _line(d, [P(sx2, sy2), P(ex2, ey2)], MAG, 0.042 * S)
    _line(d, [P(ex2, ey2), P(hndx2, hndy2)], MAG, 0.035 * S)
    _line(d, [P(sx2 - 0.02, sy2 - 0.02), P(ex2 - 0.02, ey2 - 0.02)], MAG_H, 0.014 * S)

    _ell(d, ex2, ey2, 0.032, 0.032, MAG_D)
    _ell(d, ex2 - 0.01, ey2 - 0.01, 0.022, 0.022, MAG)
    _ell(d, hndx2, hndy2, 0.032, 0.028, MAG_D)
    _ell(d, hndx2 - 0.01, hndy2 - 0.01, 0.022, 0.020, MAG)

    # ---- SPARKLES (periodic) ----
    for i in range(5):
        a = 2 * math.pi * t + i * 1.3
        r = 0.06 + 0.02 * math.sin(2 * math.pi * 2 * t + i)
        sx3 = bx + 0.22 + math.cos(a) * r
        sy3 = by - 0.18 + math.sin(a) * r
        if 0.08 < sx3 < 0.92 and 0.08 < sy3 < 0.92:
            _ell(d, sx3, sy3, 0.012, 0.012, WHITE)
            _ell(d, sx3, sy3, 0.006, 0.006, LIME_H)

    return img.resize((CELL, CELL), Image.LANCZOS)
