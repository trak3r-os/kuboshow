import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon jogger run cycle"
TAGS = ["jogger", "run", "neon", "cutout", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def P(x, y):
        return (x * S, y * S)

    # ---------- periodic quantities ----------
    phase = 2.0 * math.pi * t
    bob = 0.035 * math.sin(2.0 * phase)          # body bob (2 cycles per loop)
    swing = math.sin(phase)                      # main limb swing
    swing2 = math.sin(phase + math.pi)           # opposite limb

    # ---------- palette ----------
    CYAN = (60, 230, 255)
    CYAN_DARK = (10, 60, 80)
    CYAN_HI = (200, 250, 255)

    MAG = (255, 70, 200)
    MAG_DARK = (80, 10, 60)
    MAG_HI = (255, 190, 230)

    AMB = (255, 190, 60)
    AMB_DARK = (90, 50, 10)
    AMB_HI = (255, 235, 160)

    LIME = (140, 255, 90)
    LIME_DARK = (30, 80, 20)
    LIME_HI = (210, 255, 170)

    WHITE = (255, 255, 255)
    DARK = (20, 20, 30)

    # ---------- helper: draw a shape with outline + fill + highlight ----------
    def layered_ellipse(cx, cy, rx, ry, fill, dark, hi):
        # dark outline (slightly larger)
        d.ellipse([*P(cx - rx - 0.012, cy - ry - 0.012),
                   *P(cx + rx + 0.012, cy + ry + 0.012)], fill=dark)
        # base fill
        d.ellipse([*P(cx - rx, cy - ry), *P(cx + rx, cy + ry)], fill=fill)
        # highlight upper-left
        d.ellipse([*P(cx - rx * 0.55, cy - ry * 0.55),
                   *P(cx - rx * 0.05, cy - ry * 0.15)], fill=hi)

    def layered_poly(pts, fill, dark, hi):
        # outline: expand polygon slightly by drawing a bigger version
        # simple approach: draw dark polygon first with small offset outward
        dark_pts = []
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        for x, y in pts:
            dx = x - cx
            dy = y - cy
            L = math.hypot(dx, dy) or 1.0
            dark_pts.append((x + dx / L * 0.012, y + dy / L * 0.012))
        d.polygon([P(x, y) for x, y in dark_pts], fill=dark)
        d.polygon([P(x, y) for x, y in pts], fill=fill)
        # highlight: shrink toward upper-left
        hi_pts = []
        for x, y in pts:
            hi_pts.append((x * 0.85 + 0.15 * (cx - 0.05),
                           y * 0.85 + 0.15 * (cy - 0.05)))
        d.polygon([P(x, y) for x, y in hi_pts], fill=hi)

    def thick_line(x1, y1, x2, y2, w, fill, dark):
        # outline
        d.line([P(x1, y1), P(x2, y2)], fill=dark, width=int(w * S + 4), joint="curve")
        d.line([P(x1, y1), P(x2, y2)], fill=fill, width=int(w * S), joint="curve")

    # ---------- ground shadow ----------
    d.ellipse([*P(0.30, 0.80), *P(0.70, 0.86)], fill=(0, 0, 0, 60))

    # ---------- speed lines behind (periodic) ----------
    for i in range(4):
        k = i + 1
        s = math.sin(2.0 * math.pi * (t * 2.0 + i * 0.25))
        x = 0.16 + 0.03 * s
        y = 0.42 + i * 0.06
        length = 0.10 + 0.04 * abs(s)
        d.line([P(x, y), P(x - length, y)], fill=(255, 255, 255, 90),
               width=int(0.012 * S), joint="curve")

    # ---------- body center ----------
    hip_x = 0.50
    hip_y = 0.58 + bob
    shoulder_x = 0.50
    shoulder_y = 0.40 + bob

    # ---------- legs (back leg first, then front) ----------
    # back leg
    back_swing = swing2
    knee_bx = hip_x - 0.06 + 0.10 * back_swing
    knee_by = hip_y + 0.14 - 0.04 * back_swing
    foot_bx = knee_bx - 0.05 + 0.14 * back_swing
    foot_by = knee_by + 0.16 - 0.02 * back_swing
    thick_line(hip_x, hip_y, knee_bx, knee_by, 0.045, MAG_DARK, MAG_DARK)
    thick_line(knee_bx, knee_by, foot_bx, foot_by, 0.040, MAG_DARK, MAG_DARK)
    layered_ellipse(knee_bx, knee_by, 0.035, 0.035, MAG_DARK, MAG_DARK, MAG_HI)
    # back shoe
    layered_ellipse(foot_bx + 0.02, foot_by + 0.02, 0.055, 0.030, MAG_DARK, MAG_DARK, MAG_HI)

    # front leg
    front_swing = swing
    knee_fx = hip_x + 0.06 + 0.10 * front_swing
    knee_fy = hip_y + 0.14 - 0.04 * front_swing
    foot_fx = knee_fx + 0.05 + 0.14 * front_swing
    foot_fy = knee_fy + 0.16 - 0.02 * front_swing
    thick_line(hip_x, hip_y, knee_fx, knee_fy, 0.045, MAG, MAG_DARK)
    thick_line(knee_fx, knee_fy, foot_fx, foot_fy, 0.040, MAG, MAG_DARK)
    layered_ellipse(knee_fx, knee_fy, 0.035, 0.035, MAG, MAG_DARK, MAG_HI)
    # front shoe
    layered_ellipse(foot_fx + 0.02, foot_fy + 0.02, 0.055, 0.030, MAG, MAG_DARK, MAG_HI)

    # ---------- torso ----------
    torso_pts = [
        (shoulder_x - 0.10, shoulder_y),
        (shoulder_x + 0.10, shoulder_y),
        (hip_x + 0.09, hip_y),
        (hip_x - 0.09, hip_y),
    ]
    layered_poly(torso_pts, CYAN, CYAN_DARK, CYAN_HI)

    # belt / stripe
    belt_pts = [
        (hip_x - 0.09, hip_y - 0.02),
        (hip_x + 0.09, hip_y - 0.02),
        (hip_x + 0.08, hip_y + 0.02),
        (hip_x - 0.08, hip_y + 0.02),
    ]
    d.polygon([P(x, y) for x, y in belt_pts], fill=AMB)
    d.line([P(hip_x - 0.08, hip_y + 0.01), P(hip_x + 0.08, hip_y + 0.01)],
           fill=AMB_HI, width=int(0.008 * S))

    # chest highlight
    d.polygon([P(shoulder_x - 0.06, shoulder_y + 0.02),
               P(shoulder_x - 0.02, shoulder_y + 0.02),
               P(hip_x - 0.04, hip_y - 0.04),
               P(hip_x - 0.07, hip_y - 0.04)], fill=CYAN_HI)

    # ---------- arms ----------
    # back arm
    back_arm_swing = swing2
    elbow_bx = shoulder_x - 0.10 + 0.06 * back_arm_swing
    elbow_by = shoulder_y + 0.10 - 0.05 * back_arm_swing
    hand_bx = elbow_bx - 0.06 + 0.10 * back_arm_swing
    hand_by = elbow_by + 0.10 - 0.04 * back_arm_swing
    thick_line(shoulder_x, shoulder_y, elbow_bx, elbow_by, 0.035, LIME_DARK, LIME_DARK)
    thick_line(elbow_bx, elbow_by, hand_bx, hand_by, 0.030, LIME_DARK, LIME_DARK)
    layered_ellipse(elbow_bx, elbow_by, 0.028, 0.028, LIME_DARK, LIME_DARK, LIME_HI)
    layered_ellipse(hand_bx, hand_by, 0.030, 0.030, LIME_DARK, LIME_DARK, LIME_HI)

    # front arm
    front_arm_swing = swing
    elbow_fx = shoulder_x + 0.10 + 0.06 * front_arm_swing
    elbow_fy = shoulder_y + 0.10 - 0.05 * front_arm_swing
    hand_fx = elbow_fx + 0.06 + 0.10 * front_arm_swing
    hand_fy = elbow_fy + 0.10 - 0.04 * front_arm_swing
    thick_line(shoulder_x, shoulder_y, elbow_fx, elbow_fy, 0.035, LIME, LIME_DARK)
    thick_line(elbow_fx, elbow_fy, hand_fx, hand_fy, 0.030, LIME, LIME_DARK)
    layered_ellipse(elbow_fx, elbow_fy, 0.028, 0.028, LIME, LIME_DARK, LIME_HI)
    layered_ellipse(hand_fx, hand_fy, 0.030, 0.030, LIME, LIME_DARK, LIME_HI)

    # ---------- neck ----------
    thick_line(shoulder_x, shoulder_y - 0.02, shoulder_x + 0.02, shoulder_y - 0.10,
               0.030, CYAN_DARK, CYAN_DARK)

    # ---------- head ----------
    head_cx = shoulder_x + 0.03
    head_cy = shoulder_y - 0.16 + bob * 0.5
    layered_ellipse(head_cx, head_cy, 0.075, 0.075, CYAN, CYAN_DARK, CYAN_HI)

    # visor / face detail
    d.ellipse([*P(head_cx - 0.045, head_cy - 0.02),
               *P(head_cx + 0.045, head_cy + 0.02)], fill=DARK)
    d.ellipse([*P(head_cx - 0.030, head_cy - 0.015),
               *P(head_cx + 0.030, head_cy + 0.015)], fill=WHITE)
    # eye glint
    d.ellipse([*P(head_cx - 0.020, head_cy - 0.010),
               *P(head_cx - 0.005, head_cy + 0.005)], fill=CYAN_HI)

    # hair / cap
    cap_pts = [
        (head_cx - 0.075, head_cy - 0.05),
        (head_cx - 0.06, head_cy - 0.10),
        (head_cx + 0.02, head_cy - 0.12),
        (head_cx + 0.08, head_cy - 0.06),
        (head_cx + 0.07, head_cy - 0.02),
    ]
    layered_poly(cap_pts, AMB, AMB_DARK, AMB_HI)

    # ---------- sparkles (periodic) ----------
    for i in range(3):
        k = i + 1
        s = math.sin(2.0 * math.pi * (t * 3.0 + i * 0.33))
        sx = 0.30 + 0.05 * s + i * 0.08
        sy = 0.30 + 0.04 * math.cos(2.0 * math.pi * (t * 3.0 + i * 0.33))
        r = 0.012 + 0.008 * abs(s)
        d.ellipse([*P(sx - r, sy - r), *P(sx + r, sy + r)], fill=(255, 255, 255, 180))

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
