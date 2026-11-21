import math
from PIL import Image, ImageDraw

TITLE = "Concentric ripple rings"
TAGS = ["ripple", "rings", "neon", "loop"]
CELL = 256
FRAMES = 16
FPS = 12


def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    cx, cy = 0.5, 0.5
    base_r = 0.30

    # subtle breathing of the whole system
    breathe = 1.0 + 0.05 * math.sin(2 * math.pi * t)

    # palette: cyan, magenta, amber, lime
    hues = [
        (0, 220, 255),   # cyan
        (255, 60, 200),  # magenta
        (255, 190, 60),  # amber
        (140, 255, 90),  # lime
    ]

    # draw rings from outer to inner so inner ones sit on top
    n_rings = 5
    for i in range(n_rings):
        # phase offset per ring so they expand at staggered times
        phase = (t + i / n_rings) % 1.0
        # radius grows from small to large over the loop
        r = base_r * (0.35 + 0.65 * phase) * breathe
        # fade: alpha peaks mid-expansion, falls at extremes
        fade = math.sin(math.pi * phase)
        alpha = int(30 + 200 * fade)
        if alpha <= 0:
            continue

        hue = hues[i % len(hues)]
        # dark outline ring (slightly larger, same hue darkened)
        dark = (int(hue[0] * 0.25), int(hue[1] * 0.25), int(hue[2] * 0.25))
        outline_w = 0.022
        d.ellipse(
            [*P(cx - r - outline_w, cy - r - outline_w),
             *P(cx + r + outline_w, cy + r + outline_w)],
            fill=dark + (255,)
        )
        # base ring
        ring_w = 0.016
        d.ellipse(
            [*P(cx - r, cy - r), *P(cx + r, cy + r)],
            fill=hue + (alpha,)
        )
        # inner hole (transparent) to make it a ring
        inner = r - ring_w
        if inner > 0:
            d.ellipse(
                [*P(cx - inner, cy - inner), *P(cx + inner, cy + inner)],
                fill=(0, 0, 0, 0)
            )
        # highlight arc on upper-left of ring
        hl_w = 0.006
        hl_r = r - ring_w * 0.5
        # approximate highlight as a thin ellipse offset up-left
        d.ellipse(
            [*P(cx - hl_r - hl_w, cy - hl_r - hl_w),
             *P(cx + hl_r + hl_w, cy + hl_r + hl_w)],
            fill=(255, 255, 255, int(alpha * 0.35))
        )
        # carve out inner again to keep highlight as a thin band
        if inner > 0:
            d.ellipse(
                [*P(cx - inner, cy - inner), *P(cx + inner, cy + inner)],
                fill=(0, 0, 0, 0)
            )

    # central pulsing core
    core_r = 0.06 * (1.0 + 0.25 * math.sin(2 * math.pi * t))
    core_hue = hues[0]
    d.ellipse(
        [*P(cx - core_r - 0.012, cy - core_r - 0.012),
         *P(cx + core_r + 0.012, cy + core_r + 0.012)],
        fill=(int(core_hue[0] * 0.25), int(core_hue[1] * 0.25), int(core_hue[2] * 0.25), 255)
    )
    d.ellipse(
        [*P(cx - core_r, cy - core_r), *P(cx + core_r, cy + core_r)],
        fill=core_hue + (220,)
    )
    d.ellipse(
        [*P(cx - core_r * 0.5, cy - core_r * 0.5),
         *P(cx + core_r * 0.5, cy + core_r * 0.5)],
        fill=(255, 255, 255, 180)
    )

    # small sparkles orbiting periodically
    for k in range(6):
        ang = 2 * math.pi * (t + k / 6.0)
        sr = 0.36 * breathe
        sx = cx + sr * math.cos(ang)
        sy = cy + sr * math.sin(ang)
        s_size = 0.012 * (0.6 + 0.4 * math.sin(2 * math.pi * t + k))
        hue = hues[(k + 1) % len(hues)]
        d.ellipse(
            [*P(sx - s_size, sy - s_size), *P(sx + s_size, sy + s_size)],
            fill=hue + (200,)
        )
        d.ellipse(
            [*P(sx - s_size * 0.4, sy - s_size * 0.4),
             *P(sx + s_size * 0.4, sy + s_size * 0.4)],
            fill=(255, 255, 255, 220)
        )

    return img.resize((CELL, CELL), Image.LANCZOS)
