import math
import random
from PIL import Image, ImageDraw

TITLE = "Rotating Sun"
TAGS = ["sun", "rays", "pulse", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Sun parameters
    center = (0.5, 0.5)
    base_radius = 0.25
    pulse = 0.1 * math.sin(math.pi * 2 * t)  # Pulsing effect
    radius = base_radius + pulse

    # Sun disc (neon yellow)
    d.ellipse([*P(center[0] - radius, center[1] - radius),
               *P(center[0] + radius, center[1] + radius)],
              fill=(255, 215, 0, 200))

    # Sun rim (white highlight)
    rim_width = 0.02
    d.ellipse([*P(center[0] - radius - rim_width, center[1] - radius - rim_width),
               *P(center[0] + radius + rim_width, center[1] + radius + rim_width)],
              outline=(255, 255, 255, 150), width=int(S * rim_width * 2))

    # Sun rays (12 triangular rays, rotating and pulsing)
    ray_length = 0.4 + pulse * 0.5
    ray_width = 0.03
    ray_angle = math.pi * 2 * t  # Full rotation over one cycle

    for i in range(12):
        angle = ray_angle + i * math.pi / 6
        x1 = center[0] + math.cos(angle) * radius
        y1 = center[1] + math.sin(angle) * radius
        x2 = center[0] + math.cos(angle) * (radius + ray_length)
        y2 = center[1] + math.sin(angle) * (radius + ray_length)

        # Calculate perpendicular points for the triangle
        perp_angle = angle + math.pi / 2
        x3 = x2 + math.cos(perp_angle) * ray_width
        y3 = y2 + math.sin(perp_angle) * ray_width
        x4 = x2 - math.cos(perp_angle) * ray_width
        y4 = y2 - math.sin(perp_angle) * ray_width

        # Draw the ray (triangle)
        d.polygon([P(x1, y1), P(x3, y3), P(x4, y4)],
                 fill=(255, 215, 0, 180))

    return img.resize((CELL, CELL), Image.LANCZOS)
