import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon Audio EQ"
TAGS = ["audio", "visualizer", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Parameters
    bar_width = 0.06
    gap = 0.015
    total_width = 9 * bar_width + 8 * gap
    start_x = (1.0 - total_width) / 2.0
    base_y = 0.85
    max_height = 0.6

    # Draw 9 bars with different phases and heights
    for i in range(9):
        # Calculate bar height (periodic with different phases)
        phase = i * 0.2
        height = 0.3 + 0.5 * abs(math.sin(2 * math.pi * (t + phase)))

        # Calculate color gradient (cyan to magenta)
        hue = i / 8.0  # 0.0 to 1.0
        r = int(255 * (1 - hue))
        g = int(255 * hue)
        b = 255
        fill = (r, g, b, 200)

        # Bar position and dimensions
        x0 = start_x + i * (bar_width + gap)
        x1 = x0 + bar_width
        y0 = base_y - height * max_height
        y1 = base_y

        # Draw rounded rectangle (approximated with polygon)
        radius = 0.01
        d.rounded_rectangle([*P(x0, y0), *P(x1, y1)], radius=P(radius, radius)[0], fill=fill)

        # Add highlight
        highlight_fill = (255, 255, 255, 128)
        d.rounded_rectangle([*P(x0 + 0.005, y0 + 0.005), *P(x1 - 0.005, y0 + 0.02)], radius=P(radius, radius)[0], fill=highlight_fill)

    return img.resize((CELL, CELL), Image.LANCZOS)
