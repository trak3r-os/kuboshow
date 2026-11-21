import math
import random
from PIL import Image, ImageDraw

TITLE = "Confetti Burst"
TAGS = ["confetti", "burst", "particles", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rng = random.Random(7)

    # Colors: neon palette
    colors = [
        (0, 255, 255, 255),    # cyan
        (255, 0, 255, 255),    # magenta
        (255, 192, 0, 255),   # amber
        (128, 255, 0, 255),   # lime
        (255, 255, 255, 255)  # white
    ]

    # Confetti parameters
    num_pieces = 20
    base_size = 0.04
    max_radius = 0.4
    gravity = 0.2
    spin_rate = 3.0

    for i in range(num_pieces):
        # Randomize piece properties
        rng.seed(i + 7)  # Consistent randomness per piece
        color = colors[rng.randint(0, len(colors)-1)]
        shape = rng.choice(['rect', 'circle'])
        size = base_size * (0.7 + 0.3 * rng.random())

        # Time-varying parameters (periodic)
        phase = 2 * math.pi * i / num_pieces
        time_offset = 0.5 * math.sin(phase + 2 * math.pi * t)

        # Position calculation (ballistic path)
        time = (t + time_offset) % 1.0
        x = 0.5 + max_radius * math.sin(2 * math.pi * time) * (1.0 - time)
        y = 0.5 - max_radius * (math.cos(2 * math.pi * time) * (1.0 - time) - gravity * time**2)

        # Rotation (spin)
        rotation = spin_rate * time

        # Draw the piece
        if shape == 'rect':
            # Rotated rectangle
            w, h = size, size * 1.5
            cx, cy = P(x, y)
            points = [
                (cx + w * math.cos(rotation), cy + w * math.sin(rotation)),
                (cx - h * math.sin(rotation), cy + h * math.cos(rotation)),
                (cx - w * math.cos(rotation), cy - w * math.sin(rotation)),
                (cx + h * math.sin(rotation), cy - h * math.cos(rotation))
            ]
            d.polygon(points, fill=color)
        else:
            # Rotated circle (approximated with ellipse)
            r = size * 0.8
            d.ellipse([
                *P(x - r, y - r),
                *P(x + r, y + r)
            ], fill=color)

    return img.resize((CELL, CELL), Image.LANCZOS)
