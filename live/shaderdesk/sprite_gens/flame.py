import math
import random
from PIL import Image, ImageDraw

TITLE = "Flickering Flame"
TAGS = ["flame", "fire", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Flame parameters
    base_y = 0.8
    sway = 0.1 * math.sin(2 * math.pi * 3 * t)  # 3 cycles per loop
    flicker = 0.1 + 0.1 * math.sin(2 * math.pi * 5 * t)  # 5 cycles per loop
    width = 0.3 + 0.1 * math.sin(2 * math.pi * 2 * t)  # 2 cycles per loop

    # Flame layers (teardrops)
    layers = [
        (0.9, 0.3, 0.1, 200),  # Red (R, G, B, alpha)
        (1.0, 0.6, 0.1, 230),  # Orange
        (1.0, 0.9, 0.3, 255)   # Yellow
    ]

    for i, (r, g, b, a) in enumerate(layers):
        # Teardrop shape
        cx = 0.5 + sway
        cy = base_y - i * 0.05
        w = width * (1.0 - i * 0.1)
        h = 0.3 + flicker * (1.0 - i * 0.2)

        # Teardrop points
        points = [
            P(cx, cy - h * 0.5),
            P(cx - w * 0.5, cy - h * 0.2),
            P(cx - w * 0.3, cy),
            P(cx - w * 0.1, cy + h * 0.5),
            P(cx + w * 0.1, cy + h * 0.5),
            P(cx + w * 0.3, cy),
            P(cx + w * 0.5, cy - h * 0.2),
        ]

        # Draw with glow effect
        d.polygon(points, fill=(int(r*255), int(g*255), int(b*255), a))
        d.line(points, fill=(255, 255, 255, int(a*0.7)), width=int(S*0.01), joint="curve")

    return img.resize((CELL, CELL), Image.LANCZOS)
