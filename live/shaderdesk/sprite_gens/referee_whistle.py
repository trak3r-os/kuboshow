import math
from PIL import Image, ImageDraw

TITLE = "Whistling referee"
TAGS = ["referee", "whistle", "football", "neon", "cutout"]
CELL = 256
FRAMES = 16
FPS = 12


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # periodic quantities
    bob = math.sin(2 * math.pi * t) * 0.018
    jog = math.sin(2 * math.pi * 2 * t)
    swing = math.sin(2 * math.pi * t)
    wave = math.sin(2 * math.pi * 3 * t)
    puff = (math.sin(2 * math.pi * 4 * t) + 1) * 0.5

    # palette
    OUTLINE = (10, 20, 30, 255)
    SKIN = (255, 190, 140, 255)
    SKIN_HI = (255, 225, 190, 255)
    SKIN_SH = (200, 130, 90, 255)
    SHIRT = (40, 220, 220, 255)
    SHIRT_HI = (120, 255, 255, 255)
    SHIRT_SH = (20, 150, 160, 255)
    SHORTS = (30, 40, 60, 255)
    SHORTS_HI = (70, 90, 120, 255)
    SHORTS_SH = (15, 20, 35, 255)
    CARD = (255, 210, 60, 255)
    CARD_HI = (255, 240, 140, 255)
    CARD_SH = (200, 150, 30, 255)
    WHISTLE = (230, 230, 240, 255)
    WHISTLE_HI = (255, 255, 255, 255)
    WHISTLE_SH = (160, 170, 190, 255)
    HAIR = (40, 30, 25, 255)
    HAIR_HI = (80, 60, 50, 255)
    HAIR_SH = (20, 15, 12, 255)

    cx = 0.5
    cy = 0.55 + bob

    # ---------- LEGS (jog in place) ----------
    hip_y = cy + 0.10
    # left leg
    l_upper = math.sin(2 * math.pi * 2 * t) * 0.10
    l_lower = math.sin(2 * math.pi * 2 * t + 1.0) * 0.12
    lx1, ly1 = cx - 0.07, hip_y
    lx2, ly2 = lx1 - 0.05 + l_upper, ly1 + 0.14
    lx3, ly3 = lx2 + 0.03 + l_lower, ly2 + 0.14
    # right leg
    r_upper = math.sin(2 * math.pi * 2 * t + math.pi) * 0.10
    r_lower = math.sin(2 * math.pi * 2 * t + math.pi + 1.0) * 0.12
    rx1, ry1 = cx + 0.07, hip_y
    rx2, ry2 = rx1 + 0.05 + r_upper, ry1 + 0.14
    rx3, ry3 = rx2 - 0.03 + r_lower, ry2 + 0.14

    # leg outlines (thick)
    d.line([P(lx1, ly1), P(lx2, ly2), P(lx3, ly3)], fill=OUTLINE, width=int(0.075 * S), joint="curve")
    d.line([P(rx1, ry1), P(rx2, ry2), P(rx3, ry3)], fill=OUTLINE, width=int(0.075 * S), joint="curve")
    # leg fills
    d.line([P(lx1, ly1), P(lx2, ly2), P(lx3, ly3)], fill=SKIN, width=int(0.055 * S), joint="curve")
    d.line([P(rx1, ry1), P(rx2, ry2), P(rx3, ry3)], fill=SKIN, width=int(0.055 * S), joint="curve")
    # leg highlights
    d.line([P(lx1 - 0.01, ly1), P(lx2 - 0.01, ly2), P(lx3 - 0.01, ly3)], fill=SKIN_HI, width=int(0.02 * S), joint="curve")
    d.line([P(rx1 - 0.01, ry1), P(rx2 - 0.01, ry2), P(rx3 - 0.01, ry3)], fill=SKIN_HI, width=int(0.02 * S), joint="curve")

    # shoes
    for (sx, sy) in [(lx3, ly3), (rx3, ry3)]:
        d.ellipse([*P(sx - 0.055, sy - 0.02), *P(sx + 0.055, sy + 0.035)], fill=OUTLINE)
        d.ellipse([*P(sx - 0.045, sy - 0.015), *P(sx + 0.045, sy + 0.025)], fill=(30, 30, 40, 255))
        d.ellipse([*P(sx - 0.035, sy - 0.012), *P(sx + 0.02, sy + 0.005)], fill=(80, 80, 100, 255))

    # ---------- SHORTS ----------
    shorts_poly = [
        P(cx - 0.13, cy + 0.02),
        P(cx + 0.13, cy + 0.02),
        P(cx + 0.11, cy + 0.14),
        P(cx - 0.11, cy + 0.14),
    ]
    d.polygon(shorts_poly, fill=OUTLINE)
    shorts_inner = [
        P(cx - 0.11, cy + 0.03),
        P(cx + 0.11, cy + 0.03),
        P(cx + 0.09, cy + 0.12),
        P(cx - 0.09, cy + 0.12),
    ]
    d.polygon(shorts_inner, fill=SHORTS)
    d.polygon([
        P(cx - 0.11, cy + 0.03),
        P(cx - 0.02, cy + 0.03),
        P(cx - 0.02, cy + 0.12),
        P(cx - 0.09, cy + 0.12),
    ], fill=SHORTS_HI)
    d.polygon([
        P(cx + 0.02, cy + 0.03),
        P(cx + 0.11, cy + 0.03),
        P(cx + 0.09, cy + 0.12),
        P(cx + 0.02, cy + 0.12),
    ], fill=SHORTS_SH)

    # ---------- TORSO ----------
    torso_poly = [
        P(cx - 0.14, cy - 0.18),
        P(cx + 0.14, cy - 0.18),
        P(cx + 0.12, cy + 0.03),
        P(cx - 0.12, cy + 0.03),
    ]
    d.polygon(torso_poly, fill=OUTLINE)
    torso_inner = [
        P(cx - 0.12, cy - 0.16),
        P(cx + 0.12, cy - 0.16),
        P(cx + 0.10, cy + 0.02),
        P(cx - 0.10, cy + 0.02),
    ]
    d.polygon(torso_inner, fill=SHIRT)
    # highlight left side
    d.polygon([
        P(cx - 0.12, cy - 0.16),
        P(cx - 0.02, cy - 0.16),
        P(cx - 0.02, cy + 0.02),
        P(cx - 0.10, cy + 0.02),
    ], fill=SHIRT_HI)
    # shade right side
    d.polygon([
        P(cx + 0.02, cy - 0.16),
        P(cx + 0.12, cy - 0.16),
        P(cx + 0.10, cy + 0.02),
        P(cx + 0.02, cy + 0.02),
    ], fill=SHIRT_SH)
    # belt stripe
    d.polygon([
        P(cx - 0.12, cy - 0.02),
        P(cx + 0.12, cy - 0.02),
        P(cx + 0.11, cy + 0.01),
        P(cx - 0.11, cy + 0.01),
    ], fill=(20, 20, 30, 255))
    d.polygon([
        P(cx - 0.12, cy - 0.02),
        P(cx + 0.12, cy - 0.02),
        P(cx + 0.11, cy - 0.005),
        P(cx - 0.11, cy - 0.005),
    ], fill=(255, 255, 255, 200))

    # ---------- ARMS ----------
    # Right arm raised high holding yellow card
    sh_r = (cx + 0.13, cy - 0.15)
    elbow_r = (cx + 0.22 + swing * 0.02, cy - 0.28)
    hand_r = (cx + 0.24 + swing * 0.03, cy - 0.40 + wave * 0.02)
    d.line([P(sh_r[0], sh_r[1]), P(elbow_r[0], elbow_r[1]), P(hand_r[0], hand_r[1])],
           fill=OUTLINE, width=int(0.065 * S), joint="curve")
    d.line([P(sh_r[0], sh_r[1]), P(elbow_r[0], elbow_r[1]), P(hand_r[0], hand_r[1])],
           fill=SKIN, width=int(0.045 * S), joint="curve")
    d.line([P(sh_r[0] - 0.01, sh_r[1]), P(elbow_r[0] - 0.01, elbow_r[1]), P(hand_r[0] - 0.01, hand_r[1])],
           fill=SKIN_HI, width=int(0.018 * S), joint="curve")
    # hand
    d.ellipse([*P(hand_r[0] - 0.035, hand_r[1] - 0.035), *P(hand_r[0] + 0.035, hand_r[1] + 0.035)], fill=OUTLINE)
    d.ellipse([*P(hand_r[0] - 0.028, hand_r[1] - 0.028), *P(hand_r[0] + 0.028, hand_r[1] + 0.028)], fill=SKIN)

    # Yellow card waving
    card_angle = wave * 0.25
    card_cx = hand_r[0] + 0.02
    card_cy = hand_r[1] - 0.06
    cw, ch = 0.07, 0.10
    ca, sa = math.cos(card_angle), math.sin(card_angle)
    card_pts = [
        P(card_cx - cw * ca - ch * sa, card_cy - cw * sa + ch * ca),
        P(card_cx + cw * ca - ch * sa, card_cy + cw * sa + ch * ca),
        P(card_cx + cw * ca + ch * sa, card_cy + cw * sa - ch * ca),
        P(card_cx - cw * ca + ch * sa, card_cy - cw * sa - ch * ca),
    ]
    d.polygon(card_pts, fill=OUTLINE)
    card_inner = [
        P(card_cx - cw * 0.85 * ca - ch * 0.85 * sa, card_cy - cw * 0.85 * sa + ch * 0.85 * ca),
        P(card_cx + cw * 0.85 * ca - ch * 0.85 * sa, card_cy + cw * 0.85 * sa + ch * 0.85 * ca),
        P(card_cx + cw * 0.85 * ca + ch * 0.85 * sa, card_cy + cw * 0.85 * sa - ch * 0.85 * ca),
        P(card_cx - cw * 0.85 * ca + ch * 0.85 * sa, card_cy - cw * 0.85 * sa - ch * 0.85 * ca),
    ]
    d.polygon(card_inner, fill=CARD)
    d.polygon([
        P(card_cx - cw * 0.85 * ca - ch * 0.85 * sa, card_cy - cw * 0.85 * sa + ch * 0.85 * ca),
        P(card_cx - cw * 0.3 * ca - ch * 0.85 * sa, card_cy - cw * 0.3 * sa + ch * 0.85 * ca),
        P(card_cx - cw * 0.3 * ca + ch * 0.85 * sa, card_cy - cw * 0.3 * sa - ch * 0.85 * ca),
        P(card_cx - cw * 0.85 * ca + ch * 0.85 * sa, card_cy - cw * 0.85 * sa - ch * 0.85 * ca),
    ], fill=CARD_HI)
    d.polygon([
        P(card_cx + cw * 0.3 * ca - ch * 0.85 * sa, card_cy + cw * 0.3 * sa + ch * 0.85 * ca),
        P(card_cx + cw * 0.85 * ca - ch * 0.85 * sa, card_cy + cw * 0.85 * sa + ch * 0.85 * ca),
        P(card_cx + cw * 0.85 * ca + ch * 0.85 * sa, card_cy + cw * 0.85 * sa - ch * 0.85 * ca),
        P(card_cx + cw * 0.3 * ca + ch * 0.85 * sa, card_cy + cw * 0.3 * sa - ch * 0.85 * ca),
    ], fill=CARD_SH)

    # Left arm pointing forward/down
    sh_l = (cx - 0.13, cy - 0.15)
    elbow_l = (cx - 0.22 + swing * 0.02, cy - 0.10)
    hand_l = (cx - 0.32 + swing * 0.03, cy - 0.02)
    d.line([P(sh_l[0], sh_l[1]), P(elbow_l[0], elbow_l[1]), P(hand_l[0], hand_l[1])],
           fill=OUTLINE, width=int(0.065 * S), joint="curve")
    d.line([P(sh_l[0], sh_l[1]), P(elbow_l[0], elbow_l[1]), P(hand_l[0], hand_l[1])],
           fill=SKIN, width=int(0.045 * S), joint="curve")
    d.line([P(sh_l[0] - 0.01, sh_l[1]), P(elbow_l[0] - 0.01, elbow_l[1]), P(hand_l[0] - 0.01, hand_l[1])],
           fill=SKIN_HI, width=int(0.018 * S), joint="curve")
    d.ellipse([*P(hand_l[0] - 0.035, hand_l[1] - 0.035), *P(hand_l[0] + 0.035, hand_l[1] + 0.035)], fill=OUTLINE)
    d.ellipse([*P(hand_l[0] - 0.028, hand_l[1] - 0.028), *P(hand_l[0] + 0.028, hand_l[1] + 0.028)], fill=SKIN)

    # ---------- HEAD ----------
    head_cx = cx
    head_cy = cy - 0.28
    hr = 0.13
    d.ellipse([*P(head_cx - hr, head_cy - hr), *P(head_cx + hr, head_cy + hr)], fill=OUTLINE)
    d.ellipse([*P(head_cx - hr * 0.92, head_cy - hr * 0.92), *P(head_cx + hr * 0.92, head_cy + hr * 0.92)], fill=SKIN)
    # highlight
    d.ellipse([*P(head_cx - hr * 0.55, head_cy - hr * 0.65), *P(head_cx - hr * 0.1, head_cy - hr * 0.25)], fill=SKIN_HI)
    # shade
    d.ellipse([*P(head_cx + hr * 0.35, head_cy + hr * 0.1), *P(head_cx + hr * 0.85, head_cy + hr * 0.6)], fill=SKIN_SH)

    # hair / cap
    d.ellipse([*P(head_cx - hr * 0.95, head_cy - hr * 1.05), *P(head_cx + hr * 0.95, head_cy - hr * 0.55)], fill=OUTLINE)
    d.ellipse([*P(head_cx - hr * 0.85, head_cy - hr * 0.95), *P(head_cx + hr * 0.85, head_cy - hr * 0.55)], fill=HAIR)
    d.ellipse([*P(head_cx - hr * 0.7, head_cy - hr * 0.9), *P(head_cx - hr * 0.2, head_cy - hr * 0.65)], fill=HAIR_HI)
    # cap brim
    d.polygon([
        P(head_cx - hr * 0.9, head_cy - hr * 0.55),
        P(head_cx + hr * 0.9, head_cy - hr * 0.55),
        P(head_cx + hr * 0.85, head_cy - hr * 0.45),
        P(head_cx - hr * 0.85, head_cy - hr * 0.45),
    ], fill=OUTLINE)
    d.polygon([
        P(head_cx - hr * 0.85, head_cy - hr * 0.55),
        P(head_cx + hr * 0.85, head_cy - hr * 0.55),
        P(head_cx + hr * 0.8, head_cy - hr * 0.48),
        P(head_cx - hr * 0.8, head_cy - hr * 0.48),
    ], fill=(30, 30, 40, 255))

    # eyes (visor-like)
    d.ellipse([*P(head_cx - hr * 0.45, head_cy - hr * 0.15), *P(head_cx - hr * 0.15, head_cy + hr * 0.05)], fill=OUTLINE)
    d.ellipse([*P(head_cx + hr * 0.15, head_cy - hr * 0.15), *P(head_cx + hr * 0.45, head_cy + hr * 0.05)], fill=OUTLINE)
    d.ellipse([*P(head_cx - hr * 0.42, head_cy - hr * 0.12), *P(head_cx - hr * 0.18, head_cy + hr * 0.02)], fill=(255, 255, 255, 255))
    d.ellipse([*P(head_cx + hr * 0.18, head_cy - hr * 0.12), *P(head_cx + hr * 0.42, head_cy + hr * 0.02)], fill=(255, 255, 255, 255))
    d.ellipse([*P(head_cx - hr * 0.35, head_cy - hr * 0.08), *P(head_cx - hr * 0.25, head_cy + hr * 0.0)], fill=(20, 20, 30, 255))
    d.ellipse([*P(head_cx + hr * 0.25, head_cy - hr * 0.08), *P(head_cx + hr * 0.35, head_cy + hr * 0.0)], fill=(20, 20, 30, 255))

    # nose
    d.polygon([
        P(head_cx - 0.02, head_cy + hr * 0.15),
        P(head_cx + 0.02, head_cy + hr * 0.15),
        P(head_cx, head_cy + hr * 0.25),
    ], fill=SKIN_SH)

    # mouth (blowing whistle)
    mouth_y = head_cy + hr * 0.35
    d.ellipse([*P(head_cx - 0.035, mouth_y - 0.02), *P(head_cx + 0.035, mouth_y + 0.02)], fill=OUTLINE)
    d.ellipse([*P(head_cx - 0.025, mouth_y - 0.012), *P(head_cx + 0.025, mouth_y + 0.012)], fill=(60, 20, 20, 255))

    # whistle
    wx = head_cx + 0.05
    wy = mouth_y - 0.01
    d.ellipse([*P(wx - 0.035, wy - 0.025), *P(wx + 0.035, wy + 0.025)], fill=OUTLINE)
    d.ellipse([*P(wx - 0.028, wy - 0.018), *P(wx + 0.028, wy + 0.018)], fill=WHISTLE)
    d.ellipse([*P(wx - 0.02, wy - 0.012), *P(wx + 0.005, wy + 0.005)], fill=WHISTLE_HI)
    d.ellipse([*P(wx + 0.01, wy + 0.005), *P(wx + 0.025, wy + 0.015)], fill=WHISTLE_SH)
    # whistle strap
    d.line([P(wx - 0.03, wy - 0.02), P(head_cx - 0.02, head_cy + hr * 0.25)], fill=OUTLINE, width=int(0.012 * S))

    # ---------- SPARKLES / SOUND PUFFS ----------
    for i in range(3):
        ang = 2 * math.pi * (i / 3) + 2 * math.pi * t
        r = 0.06 + puff * 0.04
        sx = wx + math.cos(ang) * r
        sy = wy + math.sin(ang) * r
        if 0.08 < sx < 0.92 and 0.08 < sy < 0.92:
            d.ellipse([*P(sx - 0.012, sy - 0.012), *P(sx + 0.012, sy + 0.012)], fill=(255, 255, 255, int(180 * puff)))

    # small sparkle near card
    sp_ang = 2 * math.pi * t
    spx = card_cx + math.cos(sp_ang) * 0.09
    spy = card_cy + math.sin(sp_ang) * 0.09
    if 0.08 < spx < 0.92 and 0.08 < spy < 0.92:
        d.ellipse([*P(spx - 0.01, spy - 0.01), *P(spx + 0.01, spy + 0.01)], fill=(255, 255, 200, 220))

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
