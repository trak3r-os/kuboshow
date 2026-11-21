import math
from PIL import Image, ImageDraw

TITLE = "Ripple Rings"
TAGS = ["ripple", "concentric", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # 4 ripples, each with different phase and color
    colors = [
        (0, 255, 255, 255),    # cyan
        (255, 0, 255, 255),    # magenta
        (255, 255, 0, 255),    # amber
        (0, 255, 0, 255)      # lime
    ]

    for i in range(4):
        # Phase-shifted ripple expansion (0..1)
        phase = i * 0.25
        radius = (math.sin(2 * math.pi * (t + phase)) + 1) * 0.4  # 0..0.8

        # Alpha falls off with radius
        alpha = int(255 * (1 - radius / 0.8))
        color = colors[i][:3] + (alpha,)

        # Draw ring (thickness 0.05)
        r_outer = 0.5 + radius
        r_inner = r_outer - 0.05
        d.ellipse([*P(0.5 - r_outer, 0.5 - r_outer), *P(0.5 + r_outer, 0.5 + r_outer)], outline=color, width=int(0.02 * S))
        d.ellipse([*P(0.5 - r_inner, 0.5 - r_inner), *P(0.5 + r_inner, 0.5 + r_inner)], outline=color, width=int(0.02 * S))

    return img.resize((CELL, CELL), Image.LANCZOS)
