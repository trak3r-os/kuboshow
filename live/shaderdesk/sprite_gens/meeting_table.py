import math
import random
from PIL import Image, ImageDraw

TITLE = "Table talk quartet"
TAGS = ["people", "conversation", "loop", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # ---------- palette ----------
    CYAN = (40, 220, 255)
    CYAN_DARK = (10, 70, 90)
    CYAN_HI = (170, 250, 255)
    MAG = (255, 60, 200)
    MAG_DARK = (80, 10, 60)
    MAG_HI = (255, 170, 230)
    AMB = (255, 190, 60)
    AMB_DARK = (90, 50, 10)
    AMB_HI = (255, 230, 150)
    LIME = (120, 240, 90)
    LIME_DARK = (30, 80, 20)
    LIME_HI = (200, 255, 170)
    WHITE = (255, 255, 255)
    INK = (20, 20, 30)

    # ---------- periodic helpers ----------
    def wave(k, phase=0.0):
        return math.sin(2 * math.pi * k * t + phase)

    def bob(k, amp, phase=0.0):
        return amp * wave(k, phase)

    # ---------- table ----------
    table_y = 0.78
    # shadow under table
    d.ellipse([*P(0.18, table_y + 0.02), *P(0.82, table_y + 0.10)], fill=(0, 0, 0, 60))
    # table top (dark outline)
    d.polygon([P(0.14, table_y), P(0.86, table_y), P(0.80, table_y + 0.06), P(0.20, table_y + 0.06)],
              fill=(30, 20, 40, 255))
    # table top fill
    d.polygon([P(0.16, table_y + 0.005), P(0.84, table_y + 0.005), P(0.79, table_y + 0.05), P(0.21, table_y + 0.05)],
              fill=(70, 50, 90, 255))
    # table highlight
    d.polygon([P(0.18, table_y + 0.01), P(0.80, table_y + 0.01), P(0.76, table_y + 0.025), P(0.22, table_y + 0.025)],
              fill=(120, 90, 140, 255))
    # table legs
    for lx in (0.24, 0.76):
        d.line([P(lx, table_y + 0.05), P(lx + (0.02 if lx < 0.5 else -0.02), table_y + 0.14)],
               fill=(30, 20, 40, 255), width=int(0.018 * S))
        d.line([P(lx, table_y + 0.05), P(lx + (0.02 if lx < 0.5 else -0.02), table_y + 0.14)],
               fill=(70, 50, 90, 255), width=int(0.010 * S))

    # ---------- four people ----------
    # positions across the table
    people = [
        {"x": 0.24, "hue": CYAN, "dark": CYAN_DARK, "hi": CYAN_HI, "phase": 0.0, "k": 1},
        {"x": 0.42, "hue": MAG, "dark": MAG_DARK, "hi": MAG_HI, "phase": 1.2, "k": 2},
        {"x": 0.58, "hue": AMB, "dark": AMB_DARK, "hi": AMB_HI, "phase": 2.4, "k": 1},
        {"x": 0.76, "hue": LIME, "dark": LIME_DARK, "hi": LIME_HI, "phase": 3.6, "k": 2},
    ]

    # who is talking: cycle through people
    talk_idx = int(math.floor(t * 4)) % 4
    talk_phase = (t * 4) % 1.0

    for i, p in enumerate(people):
        x = p["x"]
        hue = p["hue"]
        dark = p["dark"]
        hi = p["hi"]

        # body bob
        body_y = 0.60 + bob(p["k"], 0.012, p["phase"])
        # nod amount: talking person nods more
        is_talker = (i == talk_idx)
        nod = 0.0
        if is_talker:
            nod = 0.035 * math.sin(2 * math.pi * 2 * talk_phase)
        else:
            nod = 0.012 * wave(p["k"], p["phase"] + 1.0)

        # ---- torso ----
        tw = 0.10
        th = 0.16
        tx0 = x - tw
        tx1 = x + tw
        ty0 = body_y - th
        ty1 = body_y + 0.02

        # outline
        d.polygon([P(tx0 - 0.008, ty0 - 0.008), P(tx1 + 0.008, ty0 - 0.008),
                   P(tx1 + 0.012, ty1 + 0.012), P(tx0 - 0.012, ty1 + 0.012)],
                  fill=dark)
        # base
        d.polygon([P(tx0, ty0), P(tx1, ty0), P(tx1 + 0.006, ty1 + 0.006), P(tx0 - 0.006, ty1 + 0.006)],
                  fill=hue)
        # highlight (upper-left)
        d.polygon([P(tx0 + 0.01, ty0 + 0.01), P(tx0 + 0.05, ty0 + 0.01),
                   P(tx0 + 0.04, ty1 - 0.02), P(tx0 + 0.005, ty1 - 0.02)],
                  fill=hi)
        # shade (right)
        d.polygon([P(tx1 - 0.04, ty0 + 0.01), P(tx1 - 0.005, ty0 + 0.01),
                   P(tx1 - 0.005, ty1 - 0.02), P(tx1 - 0.03, ty1 - 0.02)],
                  fill=dark)

        # belt / stripe
        belt_y = body_y - 0.04
        d.line([P(tx0 + 0.005, belt_y), P(tx1 - 0.005, belt_y)], fill=WHITE, width=int(0.012 * S))
        d.line([P(tx0 + 0.005, belt_y + 0.008), P(tx1 - 0.005, belt_y + 0.008)], fill=dark, width=int(0.006 * S))

        # ---- neck ----
        neck_x = x
        neck_y = ty0 - 0.02
        d.line([P(neck_x, neck_y), P(neck_x, ty0 + 0.02)], fill=dark, width=int(0.030 * S))
        d.line([P(neck_x, neck_y), P(neck_x, ty0 + 0.02)], fill=hue, width=int(0.022 * S))

        # ---- head ----
        head_r = 0.075
        head_cx = x
        head_cy = ty0 - 0.10 + nod
        # outline
        d.ellipse([*P(head_cx - head_r - 0.008, head_cy - head_r - 0.008),
                   *P(head_cx + head_r + 0.008, head_cy + head_r + 0.008)], fill=dark)
        # base
        d.ellipse([*P(head_cx - head_r, head_cy - head_r),
                   *P(head_cx + head_r, head_cy + head_r)], fill=hue)
        # highlight
        d.ellipse([*P(head_cx - head_r * 0.7, head_cy - head_r * 0.7),
                   *P(head_cx - head_r * 0.1, head_cy - head_r * 0.2)], fill=hi)
        # shade
        d.ellipse([*P(head_cx + head_r * 0.3, head_cy + head_r * 0.2),
                   *P(head_cx + head_r * 0.8, head_cy + head_r * 0.7)], fill=dark)

        # visor / eyes
        eye_y = head_cy - 0.01
        d.ellipse([*P(head_cx - 0.035, eye_y - 0.012), *P(head_cx - 0.015, eye_y + 0.012)], fill=INK)
        d.ellipse([*P(head_cx + 0.015, eye_y - 0.012), *P(head_cx + 0.035, eye_y + 0.012)], fill=INK)
        # eye glints
        d.ellipse([*P(head_cx - 0.030, eye_y - 0.008), *P(head_cx - 0.022, eye_y - 0.002)], fill=WHITE)
        d.ellipse([*P(head_cx + 0.020, eye_y - 0.008), *P(head_cx + 0.028, eye_y - 0.002)], fill=WHITE)

        # mouth (small)
        mouth_y = head_cy + 0.035
        if is_talker:
            d.ellipse([*P(head_cx - 0.018, mouth_y - 0.012), *P(head_cx + 0.018, mouth_y + 0.012)], fill=INK)
        else:
            d.line([P(head_cx - 0.015, mouth_y), P(head_cx + 0.015, mouth_y)], fill=INK, width=int(0.008 * S))

        # hair / cap
        cap_y = head_cy - head_r - 0.005
        d.ellipse([*P(head_cx - head_r * 0.9, cap_y - 0.02),
                   *P(head_cx + head_r * 0.9, cap_y + 0.03)], fill=dark)
        d.ellipse([*P(head_cx - head_r * 0.85, cap_y - 0.015),
                   *P(head_cx + head_r * 0.85, cap_y + 0.025)], fill=hue)
        d.ellipse([*P(head_cx - head_r * 0.6, cap_y - 0.01),
                   *P(head_cx - head_r * 0.1, cap_y + 0.015)], fill=hi)

        # ---- arms (resting on table) ----
        # left arm
        la_x = tx0 - 0.02
        la_y = body_y - 0.10
        la_angle = math.pi * 0.5 + 0.25 * wave(p["k"], p["phase"] + 0.5)
        la_len = 0.10
        la_end_x = la_x - math.cos(la_angle) * la_len
        la_end_y = la_y + math.sin(la_angle) * la_len
        # upper segment
        d.line([P(la_x, la_y), P(la_end_x, la_end_y)], fill=dark, width=int(0.030 * S))
        d.line([P(la_x, la_y), P(la_end_x, la_end_y)], fill=hue, width=int(0.022 * S))
        # joint
        d.ellipse([*P(la_end_x - 0.018, la_end_y - 0.018),
                   *P(la_end_x + 0.018, la_end_y + 0.018)], fill=dark)
        d.ellipse([*P(la_end_x - 0.012, la_end_y - 0.012),
                   *P(la_end_x + 0.012, la_end_y + 0.012)], fill=hue)
        # hand
        d.ellipse([*P(la_end_x - 0.022, la_end_y - 0.010),
                   *P(la_end_x + 0.022, la_end_y + 0.014)], fill=dark)
        d.ellipse([*P(la_end_x - 0.016, la_end_y - 0.006),
                   *P(la_end_x + 0.016, la_end_y + 0.010)], fill=hi)

        # right arm
        ra_x = tx1 + 0.02
        ra_y = body_y - 0.10
        ra_angle = math.pi * 0.5 - 0.25 * wave(p["k"], p["phase"] + 1.5)
        ra_len = 0.10
        ra_end_x = ra_x + math.cos(ra_angle) * ra_len
        ra_end_y = ra_y + math.sin(ra_angle) * ra_len
        d.line([P(ra_x, ra_y), P(ra_end_x, ra_end_y)], fill=dark, width=int(0.030 * S))
        d.line([P(ra_x, ra_y), P(ra_end_x, ra_end_y)], fill=hue, width=int(0.022 * S))
        d.ellipse([*P(ra_end_x - 0.018, ra_end_y - 0.018),
                   *P(ra_end_x + 0.018, ra_end_y + 0.018)], fill=dark)
        d.ellipse([*P(ra_end_x - 0.012, ra_end_y - 0.012),
                   *P(ra_end_x + 0.012, ra_end_y + 0.012)], fill=hue)
        d.ellipse([*P(ra_end_x - 0.022, ra_end_y - 0.010),
                   *P(ra_end_x + 0.022, ra_end_y + 0.014)], fill=dark)
        d.ellipse([*P(ra_end_x - 0.016, ra_end_y - 0.006),
                   *P(ra_end_x + 0.016, ra_end_y + 0.010)], fill=hi)

    # ---------- speech bubble over talker ----------
    talker = people[talk_idx]
    bx = talker["x"]
    by = 0.30 + bob(2, 0.015, talk_phase * 2 * math.pi)
    bw = 0.10
    bh = 0.07

    # bubble outline
    d.ellipse([*P(bx - bw - 0.008, by - bh - 0.008),
               *P(bx + bw + 0.008, by + bh + 0.008)], fill=(20, 20, 30, 255))
    # bubble fill
    d.ellipse([*P(bx - bw, by - bh), *P(bx + bw, by + bh)], fill=WHITE)
    # bubble highlight
    d.ellipse([*P(bx - bw * 0.6, by - bh * 0.6),
               *P(bx - bw * 0.1, by - bh * 0.2)], fill=(220, 240, 255))

    # tail
    d.polygon([P(bx - 0.02, by + bh), P(bx + 0.02, by + bh), P(bx - 0.01, by + bh + 0.05)],
              fill=(20, 20, 30, 255))
    d.polygon([P(bx - 0.015, by + bh), P(bx + 0.015, by + bh), P(bx - 0.005, by + bh + 0.04)],
              fill=WHITE)

    # dots inside bubble (speech)
    dot_y = by
    for j in range(3):
        dx = bx - 0.04 + j * 0.04
        dy = dot_y + bob(3, 0.008, j * 1.0 + talk_phase * 2 * math.pi)
        d.ellipse([*P(dx - 0.012, dy - 0.012), *P(dx + 0.012, dy + 0.012)], fill=INK)
        d.ellipse([*P(dx - 0.006, dy - 0.006), *P(dx + 0.006, dy + 0.006)], fill=WHITE)

    # ---------- sparkles ----------
    for s in range(6):
        sx = 0.15 + s * 0.12
        sy = 0.20 + 0.05 * math.sin(2 * math.pi * (s + 1) * t + s)
        sr = 0.008 + 0.004 * math.sin(2 * math.pi * (s + 2) * t)
        col = [CYAN, MAG, AMB, LIME][s % 4]
        d.ellipse([*P(sx - sr, sy - sr), *P(sx + sr, sy + sr)], fill=col)
        d.ellipse([*P(sx - sr * 0.5, sy - sr * 0.5), *P(sx + sr * 0.5, sy + sr * 0.5)], fill=WHITE)

    return img.resize((CELL, CELL), Image.LANCZOS)
