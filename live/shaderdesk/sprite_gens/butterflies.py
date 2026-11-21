import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon Butterflies"
TAGS = ["butterfly", "neon", "looping", "vector"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rnd = random.Random(7)

    # Figure-eight path parameters
    a = 0.3
    b = 0.2
    x0 = 0.5 + a * math.sin(2 * math.pi * t)
    y0 = 0.5 + a * math.sin(4 * math.pi * t) * 0.5
    angle = math.atan2(math.sin(4 * math.pi * t), math.cos(2 * math.pi * t))

    # Colors
    colors = [
        (0, 255, 255, 200),    # cyan
        (255, 0, 255, 200),    # magenta
        (255, 255, 0, 200)     # yellow
    ]

    # Draw three butterflies
    for i in range(3):
        # Position offset
        offset_x = 0.05 * math.sin(2 * math.pi * (t + i/3))
        offset_y = 0.05 * math.cos(2 * math.pi * (t + i/3))

        x = x0 + offset_x
        y = y0 + offset_y

        # Body
        body_size = 0.08
        d.ellipse([*P(x - body_size, y - body_size), *P(x + body_size, y + body_size)], fill=colors[i])

        # Wings (flapping)
        wing_width = 0.15 * (0.5 + 0.5 * math.sin(4 * math.pi * (t + i/3)))
        wing_height = 0.1
        wing_angle = angle + (i * math.pi/3)

        # Left wing
        left_wing = [
            P(x + math.cos(wing_angle) * wing_width, y + math.sin(wing_angle) * wing_width),
            P(x + math.cos(wing_angle + math.pi/2) * wing_height, y + math.sin(wing_angle + math.pi/2) * wing_height),
            P(x - math.cos(wing_angle) * wing_width, y - math.sin(wing_angle) * wing_width),
            P(x - math.cos(wing_angle - math.pi/2) * wing_height, y - math.sin(wing_angle - math.pi/2) * wing_height)
        ]
        d.polygon(left_wing, fill=colors[i])

        # Right wing
        right_wing = [
            P(x + math.cos(wing_angle) * wing_width, y + math.sin(wing_angle) * wing_width),
            P(x + math.cos(wing_angle - math.pi/2) * wing_height, y + math.sin(wing_angle - math.pi/2) * wing_height),
            P(x - math.cos(wing_angle) * wing_width, y - math.sin(wing_angle) * wing_width),
            P(x - math.cos(wing_angle + math.pi/2) * wing_height, y - math.sin(wing_angle + math.pi/2) * wing_height)
        ]
        d.polygon(right_wing, fill=colors[i])

        # Highlight
        highlight_size = 0.03
        d.ellipse([*P(x - highlight_size, y - highlight_size), *P(x + highlight_size, y + highlight_size)], fill=(255, 255, 255, 100))

    return img.resize((CELL, CELL), Image.LANCZOS)
