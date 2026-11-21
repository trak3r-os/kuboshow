import math
import random
from PIL import Image, ImageDraw

TITLE = "Kicking football player"
TAGS = ["sports", "football", "kick", "loop", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # ---- periodic motion quantities ----
    kick = math.sin(2 * math.pi * t)                 # -1..1 leg swing
    bob = math.sin(2 * math.pi * 2 * t)              # body bob
    ball_phase = (t + 0.5) % 1.0                     # ball arc, offset from kick
    ball_h = math.sin(2 * math.pi * ball_phase)      # 0..1 arc height
    arm_swing = math.sin(2 * math.pi * t + 0.6)

    # ---- palette ----
    CYAN = (60, 220, 255)
    CYAN_DARK = (10, 60, 90)
    CYAN_HI = (180, 250, 255)
    MAGENTA = (255, 60, 200)
    MAGENTA_DARK = (80, 10, 60)
    MAGENTA_HI = (255, 180, 240)
    AMBER = (255, 190, 60)
    AMBER_DARK = (90, 50, 10)
    AMBER_HI = (255, 230, 150)
    LIME = (120, 255, 120)
    LIME_DARK = (30, 80, 30)
    LIME_HI = (200, 255, 200)
    WHITE = (255, 255, 255)
    DARK = (20, 20, 30)

    # ---- helper: draw shape with outline + fill + highlight + shade ----
    def outlined_ellipse(cx, cy, rx, ry, fill, hi, shade, dark):
        # outline
        d.ellipse([*P(cx - rx - 0.012, cy - ry - 0.012),
                   *P(cx + rx + 0.012, cy + ry + 0.012)], fill=dark)
        # base
        d.ellipse([*P(cx - rx, cy - ry), *P(cx + rx, cy + ry)], fill=fill)
        # highlight (upper-left)
        d.ellipse([*P(cx - rx * 0.55, cy - ry * 0.55),
                   *P(cx - rx * 0.05, cy - ry * 0.15)], fill=hi)
        # shade (lower-right)
        d.ellipse([*P(cx + rx * 0.15, cy + ry * 0.25),
                   *P(cx + rx * 0.75, cy + ry * 0.75)], fill=shade)

    def outlined_poly(pts, fill, hi, shade, dark):
        # outline
        d.polygon([P(x, y) for (x, y) in pts], fill=dark)
        # base
        d.polygon([P(x, y) for (x, y) in pts], fill=fill)
        # highlight strip (upper-left of polygon)
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        hi_pts = [(x * 0.7 + cx * 0.3, y * 0.7 + cy * 0.3) for (x, y) in pts]
        d.polygon([P(x, y) for (x, y) in hi_pts], fill=hi)
        # shade strip (lower-right)
        sh_pts = [(x * 0.85 + cx * 0.15, y * 0.85 + cy * 0.15) for (x, y) in pts]
        d.polygon([P(x, y) for (x, y) in sh_pts], fill=shade)

    def outlined_line(x1, y1, x2, y2, w, fill, hi, shade, dark):
        # outline
        d.line([P(x1, y1), P(x2, y2)], fill=dark, width=int(w * S + 4), joint="curve")
        # base
        d.line([P(x1, y1), P(x2, y2)], fill=fill, width=int(w * S), joint="curve")
        # highlight (offset upper-left)
        d.line([P(x1 - 0.01, y1 - 0.01), P(x2 - 0.01, y2 - 0.01)],
               fill=hi, width=int(w * S * 0.35), joint="curve")
        # shade (offset lower-right)
        d.line([P(x1 + 0.012, y1 + 0.012), P(x2 + 0.012, y2 + 0.012)],
               fill=shade, width=int(w * S * 0.35), joint="curve")

    # ---- ground shadow (soft, periodic) ----
    shadow_w = 0.22 + 0.04 * abs(kick)
    d.ellipse([*P(0.5 - shadow_w, 0.86), *P(0.5 + shadow_w, 0.92)],
              fill=(0, 0, 0, 60))

    # ---- body bob ----
    body_y = 0.52 + 0.03 * bob

    # ---- torso (jersey) ----
    torso_pts = [
        (0.36, body_y - 0.10),
        (0.44, body_y - 0.14),
        (0.56, body_y - 0.14),
        (0.64, body_y - 0.10),
        (0.62, body_y + 0.12),
        (0.38, body_y + 0.12),
    ]
    outlined_poly(torso_pts, CYAN, CYAN_HI, CYAN_DARK, CYAN_DARK)

    # jersey stripe
    d.polygon([P(0.40, body_y + 0.02), P(0.60, body_y + 0.02),
               P(0.60, body_y + 0.06), P(0.40, body_y + 0.06)], fill=MAGENTA)
    d.polygon([P(0.40, body_y + 0.02), P(0.60, body_y + 0.02),
               P(0.60, body_y + 0.03), P(0.40, body_y + 0.03)], fill=MAGENTA_HI)

    # belt
    d.polygon([P(0.38, body_y + 0.10), P(0.62, body_y + 0.10),
               P(0.62, body_y + 0.14), P(0.38, body_y + 0.14)], fill=AMBER_DARK)
    d.polygon([P(0.40, body_y + 0.11), P(0.60, body_y + 0.11),
               P(0.60, body_y + 0.12), P(0.40, body_y + 0.12)], fill=AMBER)

    # ---- head ----
    head_cx = 0.50
    head_cy = body_y - 0.24
    outlined_ellipse(head_cx, head_cy, 0.11, 0.11, LIME, LIME_HI, LIME_DARK, LIME_DARK)

    # hair / cap
    d.polygon([P(0.40, head_cy - 0.08), P(0.50, head_cy - 0.16),
               P(0.60, head_cy - 0.08), P(0.60, head_cy - 0.04),
               P(0.40, head_cy - 0.04)], fill=MAGENTA_DARK)
    d.polygon([P(0.42, head_cy - 0.07), P(0.50, head_cy - 0.14),
               P(0.58, head_cy - 0.07), P(0.58, head_cy - 0.05),
               P(0.42, head_cy - 0.05)], fill=MAGENTA)

    # visor / eye
    d.ellipse([*P(head_cx + 0.02, head_cy - 0.03),
               *P(head_cx + 0.07, head_cy + 0.02)], fill=WHITE)
    d.ellipse([*P(head_cx + 0.035, head_cy - 0.01),
               *P(head_cx + 0.055, head_cy + 0.015)], fill=DARK)

    # ---- arms ----
    shoulder_x = 0.44
    shoulder_y = body_y - 0.08
    arm_angle = arm_swing * 0.5
    elbow_x = shoulder_x - 0.10 + 0.04 * math.cos(arm_angle)
    elbow_y = shoulder_y + 0.10 + 0.04 * math.sin(arm_angle)
    hand_x = elbow_x - 0.06 + 0.05 * math.cos(arm_angle + 0.5)
    hand_y = elbow_y + 0.08 + 0.05 * math.sin(arm_angle + 0.5)

    outlined_line(shoulder_x, shoulder_y, elbow_x, elbow_y, 0.035,
                  CYAN, CYAN_HI, CYAN_DARK, CYAN_DARK)
    outlined_line(elbow_x, elbow_y, hand_x, hand_y, 0.030,
                  CYAN, CYAN_HI, CYAN_DARK, CYAN_DARK)
    outlined_ellipse(hand_x, hand_y, 0.035, 0.035, AMBER, AMBER_HI, AMBER_DARK, AMBER_DARK)

    # ---- kicking leg (forward kinematics) ----
    hip_x = 0.50
    hip_y = body_y + 0.12
    leg_angle = kick * 0.9
    knee_x = hip_x + 0.10 * math.sin(leg_angle)
    knee_y = hip_y + 0.14 * math.cos(leg_angle)
    foot_x = knee_x + 0.12 * math.sin(leg_angle + 0.4)
    foot_y = knee_y + 0.14 * math.cos(leg_angle + 0.4)

    outlined_line(hip_x, hip_y, knee_x, knee_y, 0.045,
                  MAGENTA, MAGENTA_HI, MAGENTA_DARK, MAGENTA_DARK)
    outlined_line(knee_x, knee_y, foot_x, foot_y, 0.040,
                  MAGENTA, MAGENTA_HI, MAGENTA_DARK, MAGENTA_DARK)
    outlined_ellipse(knee_x, knee_y, 0.045, 0.045,
                     MAGENTA_HI, WHITE, MAGENTA_DARK, MAGENTA_DARK)

    # shoe
    shoe_angle = leg_angle + 0.4
    shoe_x = foot_x + 0.04 * math.sin(shoe_angle)
    shoe_y = foot_y + 0.04 * math.cos(shoe_angle)
    outlined_ellipse(shoe_x, shoe_y, 0.055, 0.035,
                     AMBER, AMBER_HI, AMBER_DARK, AMBER_DARK)

    # ---- standing leg ----
    stand_x = 0.42
    stand_y = body_y + 0.12
    stand_knee_x = stand_x - 0.02
    stand_knee_y = stand_y + 0.14
    stand_foot_x = stand_knee_x - 0.02
    stand_foot_y = stand_knee_y + 0.14

    outlined_line(stand_x, stand_y, stand_knee_x, stand_knee_y, 0.045,
                  MAGENTA, MAGENTA_HI, MAGENTA_DARK, MAGENTA_DARK)
    outlined_line(stand_knee_x, stand_knee_y, stand_foot_x, stand_foot_y, 0.040,
                  MAGENTA, MAGENTA_HI, MAGENTA_DARK, MAGENTA_DARK)
    outlined_ellipse(stand_knee_x, stand_knee_y, 0.045, 0.045,
                     MAGENTA_HI, WHITE, MAGENTA_DARK, MAGENTA_DARK)
    outlined_ellipse(stand_foot_x, stand_foot_y, 0.055, 0.035,
                     AMBER, AMBER_HI, AMBER_DARK, AMBER_DARK)

    # ---- football (arc) ----
    ball_x = 0.50 + 0.18 * math.sin(2 * math.pi * ball_phase)
    ball_y = 0.80 - 0.35 * ball_h
    ball_r = 0.055

    outlined_ellipse(ball_x, ball_y, ball_r, ball_r,
                     WHITE, (255, 255, 255), (180, 180, 200), DARK)

    # ball pentagon pattern
    d.polygon([P(ball_x - 0.02, ball_y - 0.02),
               P(ball_x + 0.02, ball_y - 0.02),
               P(ball_x + 0.03, ball_y + 0.02),
               P(ball_x, ball_y + 0.04),
               P(ball_x - 0.03, ball_y + 0.02)], fill=DARK)

    # ---- sparkles (periodic) ----
    for i in range(5):
        phase = (t + i / 5.0) % 1.0
        sx = 0.25 + 0.5 * math.sin(2 * math.pi * phase + i)
        sy = 0.30 + 0.4 * math.cos(2 * math.pi * phase + i * 1.3)
        sr = 0.012 + 0.008 * math.sin(2 * math.pi * phase * 2)
        if 0.08 < sx < 0.92 and 0.08 < sy < 0.92:
            d.ellipse([*P(sx - sr, sy - sr), *P(sx + sr, sy + sr)],
                      fill=(255, 255, 255, 180))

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
