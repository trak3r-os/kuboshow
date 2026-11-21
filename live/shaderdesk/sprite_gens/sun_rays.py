import math
from PIL import Image, ImageDraw

TITLE = "Pulsing sun with rotating rays"
TAGS = ["sun", "rays", "neon", "loop", "vj"]
CELL = 256
FRAMES = 16
FPS = 12


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    cx, cy = 0.5, 0.5
    pulse = 1.0 + 0.06 * math.sin(2 * math.pi * 2 * t)
    disc_r = 0.20 * pulse

    # --- RAYS (12 triangular rays, rotating + pulsing) ---
    ray_rot = 2 * math.pi * t
    for i in range(12):
        ang = ray_rot + i * (2 * math.pi / 12)
        base_r = disc_r * 0.95
        tip_r = disc_r + 0.16 + 0.05 * math.sin(2 * math.pi * 3 * t + i * 1.7)
        half_w = 0.055

        # base points on the disc edge
        bx1 = cx + base_r * math.cos(ang - half_w)
        by1 = cy + base_r * math.sin(ang - half_w)
        bx2 = cx + base_r * math.cos(ang + half_w)
        by2 = cy + base_r * math.sin(ang + half_w)
        tx = cx + tip_r * math.cos(ang)
        ty = cy + tip_r * math.sin(ang)

        # dark outline (slightly larger ray)
        ow = 0.012
        ox1 = cx + (base_r - ow) * math.cos(ang - half_w - 0.02)
        oy1 = cy + (base_r - ow) * math.sin(ang - half_w - 0.02)
        ox2 = cx + (base_r - ow) * math.cos(ang + half_w + 0.02)
        oy2 = cy + (base_r - ow) * math.sin(ang + half_w + 0.02)
        otx = cx + (tip_r + ow) * math.cos(ang)
        oty = cy + (tip_r + ow) * math.sin(ang)
        d.polygon([P(ox1, oy1), P(ox2, oy2), P(otx, oty)], fill=(120, 40, 10, 255))

        # base fill (amber)
        d.polygon([P(bx1, by1), P(bx2, by2), P(tx, ty)], fill=(255, 170, 40, 255))

        # highlight on lit side (upper-left of ray)
        hx = cx + (base_r + 0.02) * math.cos(ang - half_w * 0.6)
        hy = cy + (base_r + 0.02) * math.sin(ang - half_w * 0.6)
        htx = cx + (tip_r - 0.03) * math.cos(ang - half_w * 0.3)
        hty = cy + (tip_r - 0.03) * math.sin(ang - half_w * 0.3)
        d.polygon([P(hx, hy), P(bx2, by2), P(htx, hty)], fill=(255, 230, 120, 255))

    # --- DISC outline ---
    d.ellipse([*P(cx - disc_r - 0.015, cy - disc_r - 0.015),
               *P(cx + disc_r + 0.015, cy + disc_r + 0.015)],
              fill=(120, 40, 10, 255))

    # --- DISC base fill (amber) ---
    d.ellipse([*P(cx - disc_r, cy - disc_r),
               *P(cx + disc_r, cy + disc_r)],
              fill=(255, 170, 40, 255))

    # --- DISC highlight (upper-left crescent) ---
    hr = disc_r * 0.85
    d.ellipse([*P(cx - hr * 0.55, cy - hr * 0.55),
               *P(cx + hr * 0.15, cy + hr * 0.15)],
              fill=(255, 230, 120, 255))

    # --- DISC darker shade (lower-right crescent) ---
    sr = disc_r * 0.9
    d.ellipse([*P(cx + sr * 0.1, cy + sr * 0.1),
               *P(cx + sr * 0.85, cy + sr * 0.85)],
              fill=(200, 110, 20, 255))

    # --- Inner core glow (smaller disc) ---
    core_r = disc_r * 0.45
    d.ellipse([*P(cx - core_r, cy - core_r),
               *P(cx + core_r, cy + core_r)],
              fill=(255, 240, 180, 255))

    # --- Sparkles orbiting the sun (periodic) ---
    for i in range(6):
        sp_ang = 2 * math.pi * t * 2 + i * (2 * math.pi / 6)
        sp_r = disc_r + 0.22 + 0.03 * math.sin(2 * math.pi * 4 * t + i)
        sx = cx + sp_r * math.cos(sp_ang)
        sy = cy + sp_r * math.sin(sp_ang)
        sr = 0.018 + 0.008 * math.sin(2 * math.pi * 5 * t + i * 2.1)
        d.ellipse([*P(sx - sr, sy - sr), *P(sx + sr, sy + sr)],
                  fill=(255, 255, 255, 255))

    return img.resize((CELL, CELL), Image.LANCZOS)
