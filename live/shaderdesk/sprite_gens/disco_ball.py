import math
import random
from PIL import Image, ImageDraw

TITLE = "Mirror Disco Ball"
TAGS = ["disco", "rotating", "neon", "facet"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    r = random.Random(7)

    # Chain (3 links)
    chain_y = 0.2
    chain_spacing = 0.05
    for i in range(3):
        y = chain_y + i * chain_spacing
        d.line([*P(0.5, y - 0.02), *P(0.5, y + 0.02)], fill=(200, 200, 200, 255), width=int(S * 0.005), joint="curve")

    # Disco ball
    ball_center = (0.5, 0.5)
    ball_radius = 0.3
    rotation = math.pi * 2 * t

    # Facet grid (12x12)
    facet_size = ball_radius * 2 / 12
    for i in range(12):
        for j in range(12):
            angle = math.atan2(j - 6, i - 6) + rotation
            x = ball_center[0] + math.cos(angle) * (ball_radius - facet_size * (i + j) / 24)
            y = ball_center[1] + math.sin(angle) * (ball_radius - facet_size * (i + j) / 24)

            # Color based on position
            hue = (i + j) % 4
            if hue == 0:
                color = (0, 255, 255, 255)  # Cyan
            elif hue == 1:
                color = (255, 0, 255, 255)  # Magenta
            elif hue == 2:
                color = (255, 255, 0, 255)  # Yellow
            else:
                color = (0, 255, 0, 255)  # Lime

            # Shift facets based on time
            shift_x = math.sin(rotation + i * 0.5) * 0.02
            shift_y = math.cos(rotation + j * 0.5) * 0.02

            d.ellipse([
                *P(x - facet_size/2 + shift_x, y - facet_size/2 + shift_y),
                *P(x + facet_size/2 + shift_x, y + facet_size/2 + shift_y)
            ], fill=color)

            # Highlight
            highlight_size = facet_size * 0.3
            d.ellipse([
                *P(x - highlight_size/2 + shift_x * 0.5, y - highlight_size/2 + shift_y * 0.5),
                *P(x + highlight_size/2 + shift_x * 0.5, y + highlight_size/2 + shift_y * 0.5)
            ], fill=(255, 255, 255, 255))

    # Light flecks
    for _ in range(15):
        angle = r.random() * math.pi * 2
        dist = r.uniform(0.4, 0.6)
        x = ball_center[0] + math.cos(angle) * dist
        y = ball_center[1] + math.sin(angle) * dist
        size = r.uniform(0.005, 0.015)
        d.ellipse([
            *P(x - size, y - size),
            *P(x + size, y + size)
        ], fill=(255, 255, 255, 255))

    return img.resize((CELL, CELL), Image.LANCZOS)
