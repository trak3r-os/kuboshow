import math
import random
from PIL import Image, ImageDraw

TITLE = "Flickering Lightning"
TAGS = ["neon", "electric", "dynamic"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rng = random.Random(7)

    # Flickering glow (main bolt)
    glow_alpha = 128 + int(127 * math.sin(4 * math.pi * t))
    d.polygon([
        *P(0.5, 0.2), *P(0.4, 0.4), *P(0.55, 0.45),
        *P(0.45, 0.6), *P(0.55, 0.65), *P(0.4, 0.8),
        *P(0.5, 0.8)
    ], fill=(255, 255, 255, glow_alpha))

    # Main bolt (cyan)
    d.line([
        *P(0.5, 0.2), *P(0.4, 0.4), *P(0.55, 0.45),
        *P(0.45, 0.6), *P(0.55, 0.65), *P(0.4, 0.8)
    ], fill=(0, 255, 255, 255), width=int(S * 0.02), joint="curve")

    # Rim highlight (white)
    d.line([
        *P(0.5, 0.2), *P(0.4, 0.4), *P(0.55, 0.45),
        *P(0.45, 0.6), *P(0.55, 0.65), *P(0.4, 0.8)
    ], fill=(255, 255, 255, 128), width=int(S * 0.01), joint="curve")

    # Sparks (randomly placed but periodic)
    spark_count = 5
    for i in range(spark_count):
        angle = 2 * math.pi * (i + t) / spark_count
        radius = 0.1 + 0.05 * math.sin(3 * math.pi * t)
        x = 0.5 + radius * math.cos(angle)
        y = 0.5 + radius * math.sin(angle)
        size = 0.02 + 0.01 * math.sin(2 * math.pi * (t + i/5))
        d.ellipse([
            *P(x - size, y - size),
            *P(x + size, y + size)
        ], fill=(255, 255, 0, 200))

    return img.resize((CELL, CELL), Image.LANCZOS)
