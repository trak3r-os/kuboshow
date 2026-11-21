import math
import random
from PIL import Image, ImageDraw

TITLE = "Twinkling Stars"
TAGS = ["neon", "sparkle", "vector"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Star positions (unit coordinates)
    stars = [
        (0.3, 0.3), (0.7, 0.3),
        (0.5, 0.5), (0.3, 0.7), (0.7, 0.7)
    ]

    # Star colors (neon palette)
    colors = [
        (0, 255, 255, 255),    # Cyan
        (255, 0, 255, 255),    # Magenta
        (255, 255, 0, 255),    # Amber
        (0, 255, 128, 255),    # Lime
        (255, 255, 255, 255)   # White
    ]

    # Draw each star with twinkling effect
    for i, (x, y) in enumerate(stars):
        # Twinkle parameters (staggered phases)
        phase = i * 0.2
        scale = 0.1 + 0.05 * math.sin(2 * math.pi * (t + phase))
        rotation = math.pi * 0.5 * math.sin(2 * math.pi * (t + phase * 0.7))

        # Star points (4-pointed star)
        points = []
        for j in range(5):
            angle = rotation + j * math.pi * 2 / 5
            r = scale if j % 2 == 0 else scale * 0.5
            points.append((x + r * math.cos(angle), y + r * math.sin(angle)))

        # Draw star with rim
        d.polygon([P(*p) for p in points], fill=colors[i % len(colors)])
        d.line([P(*p) for p in points + [points[0]]], fill=(255, 255, 255, 128), width=int(S * 0.01), joint="curve")

    return img.resize((CELL, CELL), Image.LANCZOS)
