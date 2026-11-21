import math
import random
from PIL import Image, ImageDraw

TITLE = "Boxy robot dancing"
TAGS = ["robot", "dance", "neon", "cutout", "vj"]
CELL = 256
FRAMES = 16
FPS = 12

RNG = random.Random(7)

# Palette
CYAN   = (0, 230, 255)
MAGENTA= (255, 60, 200)
AMBER  = (255, 180, 40)
LIME   = (140, 255, 80)
WHITE  = (255, 255, 255)

def dark(c):
    return (int(c[0]*0.18), int(c[1]*0.18), int(c[2]*0.18))

def light(c):
    return (min(255, int(c[0]*1.15 + 40)), min(255, int(c[1]*1.15 + 40)), min(255, int(c[2]*1.15 + 40)))

def shade(c):
    return (int(c[0]*0.55), int(c[1]*0.55), int(c[2]*0.55))

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Periodic quantities
    bob   = math.sin(2 * math.pi * t)            # body bob
    sway  = math.sin(2 * math.pi * t + 0.6)      # torso sway
    blink = 0.5 + 0.5 * math.sin(2 * math.pi * 3 * t)  # antenna light
    stepL = math.sin(2 * math.pi * t)            # left leg phase
    stepR = math.sin(2 * math.pi * t + math.pi)  # right leg phase (opposite)
    armL  = math.sin(2 * math.pi * t + 0.4)
    armR  = math.sin(2 * math.pi * t + math.pi + 0.4)

    # Center of body
    cx = 0.5
    cy = 0.55 + 0.03 * bob

    # ---------- LEGS (behind torso) ----------
    def leg(phase, side):
        hip_x = cx + side * 0.09
        hip_y = cy + 0.16
        # upper leg angle
        a1 = math.pi / 2 + 0.35 * phase
        knee_x = hip_x + 0.10 * math.cos(a1)
        knee_y = hip_y + 0.10 * math.sin(a1)
        # lower leg angle
        a2 = math.pi / 2 - 0.25 * phase
        foot_x = knee_x + 0.10 * math.cos(a2)
        foot_y = knee_y + 0.10 * math.sin(a2)
        # outline
        d.line([P(hip_x, hip_y), P(knee_x, knee_y)], fill=dark(CYAN), width=int(0.055*S))
        d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=dark(CYAN), width=int(0.055*S))
        # base
        d.line([P(hip_x, hip_y), P(knee_x, knee_y)], fill=CYAN, width=int(0.045*S))
        d.line([P(knee_x, knee_y), P(foot_x, foot_y)], fill=CYAN, width=int(0.045*S))
        # highlight
        d.line([P(hip_x - 0.01, hip_y - 0.01), P(knee_x - 0.01, knee_y - 0.01)], fill=light(CYAN), width=int(0.015*S))
        # joints
        d.ellipse([*P(knee_x-0.035, knee_y-0.035), *P(knee_x+0.035, knee_y+0.035)], fill=dark(CYAN))
        d.ellipse([*P(knee_x-0.025, knee_y-0.025), *P(knee_x+0.025, knee_y+0.025)], fill=CYAN)
        # foot
        fx = foot_x + 0.02 * side
        fy = foot_y + 0.02
        d.ellipse([*P(fx-0.055, fy-0.03), *P(fx+0.055, fy+0.03)], fill=dark(AMBER))
        d.ellipse([*P(fx-0.045, fy-0.025), *P(fx+0.045, fy+0.025)], fill=AMBER)
        d.ellipse([*P(fx-0.03, fy-0.02), *P(fx+0.02, fy+0.01)], fill=light(AMBER))

    leg(stepL, -1)
    leg(stepR, 1)

    # ---------- TORSO ----------
    tw = 0.16
    th = 0.22
    tx = cx + 0.02 * sway
    ty = cy
    # outline polygon
    torso_pts = [
        P(tx - tw, ty - th),
        P(tx + tw, ty - th),
        P(tx + tw * 0.9, ty + th),
        P(tx - tw * 0.9, ty + th),
    ]
    d.polygon(torso_pts, fill=dark(MAGENTA))
    # base
    torso_pts2 = [
        P(tx - tw*0.92, ty - th*0.92),
        P(tx + tw*0.92, ty - th*0.92),
        P(tx + tw*0.82, ty + th*0.92),
        P(tx - tw*0.82, ty + th*0.92),
    ]
    d.polygon(torso_pts2, fill=MAGENTA)
    # highlight (upper-left)
    hl = [
        P(tx - tw*0.85, ty - th*0.85),
        P(tx - tw*0.3, ty - th*0.85),
        P(tx - tw*0.25, ty + th*0.2),
        P(tx - tw*0.75, ty + th*0.2),
    ]
    d.polygon(hl, fill=light(MAGENTA))
    # shade (lower-right)
    sh = [
        P(tx + tw*0.3, ty - th*0.5),
        P(tx + tw*0.85, ty - th*0.5),
        P(tx + tw*0.75, ty + th*0.85),
        P(tx + tw*0.25, ty + th*0.85),
    ]
    d.polygon(sh, fill=shade(MAGENTA))
    # belt stripe
    d.line([P(tx - tw*0.8, ty + 0.02), P(tx + tw*0.8, ty + 0.02)], fill=dark(AMBER), width=int(0.03*S))
    d.line([P(tx - tw*0.75, ty + 0.02), P(tx + tw*0.75, ty + 0.02)], fill=AMBER, width=int(0.018*S))

    # ---------- ARMS ----------
    def arm(phase, side):
        sh_x = cx + side * (tw + 0.02)
        sh_y = cy - th * 0.5
        # upper arm: right angle bend
        a1 = math.pi / 2 + side * 0.5 + 0.6 * phase
        elbow_x = sh_x + side * 0.12 * math.cos(a1)
        elbow_y = sh_y + 0.12 * math.sin(a1)
        # lower arm
        a2 = a1 + side * 0.9 + 0.4 * phase
        hand_x = elbow_x + side * 0.10 * math.cos(a2)
        hand_y = elbow_y + 0.10 * math.sin(a2)
        # outline
        d.line([P(sh_x, sh_y), P(elbow_x, elbow_y)], fill=dark(LIME), width=int(0.055*S))
        d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=dark(LIME), width=int(0.055*S))
        # base
        d.line([P(sh_x, sh_y), P(elbow_x, elbow_y)], fill=LIME, width=int(0.045*S))
        d.line([P(elbow_x, elbow_y), P(hand_x, hand_y)], fill=LIME, width=int(0.045*S))
        # highlight
        d.line([P(sh_x - 0.01, sh_y - 0.01), P(elbow_x - 0.01, elbow_y - 0.01)], fill=light(LIME), width=int(0.015*S))
        # joint
        d.ellipse([*P(elbow_x-0.035, elbow_y-0.035), *P(elbow_x+0.035, elbow_y+0.035)], fill=dark(LIME))
        d.ellipse([*P(elbow_x-0.025, elbow_y-0.025), *P(elbow_x+0.025, elbow_y+0.025)], fill=LIME)
        # hand
        d.ellipse([*P(hand_x-0.045, hand_y-0.04), *P(hand_x+0.045, hand_y+0.04)], fill=dark(WHITE))
        d.ellipse([*P(hand_x-0.035, hand_y-0.03), *P(hand_x+0.035, hand_y+0.03)], fill=WHITE)
        d.ellipse([*P(hand_x-0.02, hand_y-0.02), *P(hand_x+0.015, hand_y+0.01)], fill=light(WHITE))

    arm(armL, -1)
    arm(armR, 1)

    # ---------- HEAD ----------
    hx = cx + 0.03 * sway
    hy = cy - th - 0.10 + 0.02 * bob
    hr = 0.11
    # outline
    d.ellipse([*P(hx-hr, hy-hr), *P(hx+hr, hy+hr)], fill=dark(CYAN))
    # base
    d.ellipse([*P(hx-hr*0.92, hy-hr*0.92), *P(hx+hr*0.92, hy+hr*0.92)], fill=CYAN)
    # highlight
    d.ellipse([*P(hx-hr*0.7, hy-hr*0.7), *P(hx-hr*0.1, hy-hr*0.1)], fill=light(CYAN))
    # shade
    d.ellipse([*P(hx+hr*0.2, hy+hr*0.2), *P(hx+hr*0.85, hy+hr*0.85)], fill=shade(CYAN))
    # visor / eyes
    d.ellipse([*P(hx-0.06, hy-0.03), *P(hx-0.02, hy+0.02)], fill=dark(WHITE))
    d.ellipse([*P(hx+0.02, hy-0.03), *P(hx+0.06, hy+0.02)], fill=dark(WHITE))
    d.ellipse([*P(hx-0.055, hy-0.025), *P(hx-0.025, hy+0.015)], fill=WHITE)
    d.ellipse([*P(hx+0.025, hy-0.025), *P(hx+0.055, hy+0.015)], fill=WHITE)
    # mouth
    d.line([P(hx-0.04, hy+0.05), P(hx+0.04, hy+0.05)], fill=dark(AMBER), width=int(0.012*S))
    d.line([P(hx-0.035, hy+0.05), P(hx+0.035, hy+0.05)], fill=AMBER, width=int(0.008*S))

    # ---------- ANTENNA ----------
    ax = hx
    ay = hy - hr
    tip_x = ax + 0.03 * math.sin(2 * math.pi * t + 1.2)
    tip_y = ay - 0.10
    d.line([P(ax, ay), P(tip_x, tip_y)], fill=dark(AMBER), width=int(0.025*S))
    d.line([P(ax, ay), P(tip_x, tip_y)], fill=AMBER, width=int(0.018*S))
    # blinking light
    lr = 0.035 * (0.6 + 0.4 * blink)
    d.ellipse([*P(tip_x-lr, tip_y-lr), *P(tip_x+lr, tip_y+lr)], fill=dark(MAGENTA))
    d.ellipse([*P(tip_x-lr*0.8, tip_y-lr*0.8), *P(tip_x+lr*0.8, tip_y+lr*0.8)], fill=MAGENTA)
    d.ellipse([*P(tip_x-lr*0.4, tip_y-lr*0.4), *P(tip_x+lr*0.4, tip_y+lr*0.4)], fill=light(MAGENTA))

    # ---------- SPARKLES (secondary motion) ----------
    for i in range(5):
        ang = 2 * math.pi * t + i * 1.3
        sx = cx + 0.28 * math.cos(ang)
        sy = cy - 0.15 + 0.18 * math.sin(ang)
        sr = 0.012 + 0.008 * math.sin(2 * math.pi * t + i)
        col = [AMBER, MAGENTA, LIME, CYAN, WHITE][i % 5]
        d.ellipse([*P(sx-sr, sy-sr), *P(sx+sr, sy+sr)], fill=dark(col))
        d.ellipse([*P(sx-sr*0.7, sy-sr*0.7), *P(sx+sr*0.7, sy+sr*0.7)], fill=col)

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
