import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon Ring Spinner"
TAGS = ["neon", "rotating", "concentric", "pulsing"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Center and scaling
    cx, cy = 0.5, 0.5
    base_radius = 0.35
    pulse = 0.05 * math.sin(math.pi * 2 * t)  # Pulsing effect

    # Colors (neon palette)
    colors = [
        (0, 255, 255, 255),    # Cyan
        (255, 0, 255, 255),    # Magenta
        (255, 255, 0, 255),   # Amber
        (0, 255, 0, 255),     # Lime
        (255, 255, 255, 255)  # White
    ]

    # Draw concentric rings with dashed segments
    for i in range(4):
        radius = base_radius * (i + 1) + pulse
        thickness = 0.05 + 0.03 * math.sin(math.pi * 2 * t * (i + 1))  # Increased thickness
        color = colors[i % len(colors)]

        # Alternate rotation directions
        angle_offset = math.pi * 2 * t * (1 if i % 2 == 0 else -1)

        # Draw dashed segments
        for j in range(16):  # More segments for better coverage
            angle = angle_offset + math.pi * 2 * j / 16
            start_angle = angle - thickness / radius
            end_angle = angle + thickness / radius

            # Calculate points for the segment
            x1 = cx + radius * math.cos(start_angle)
            y1 = cy + radius * math.sin(start_angle)
            x2 = cx + radius * math.cos(end_angle)
            y2 = cy + radius * math.sin(end_angle)

            # Draw the segment with increased width
            d.line([*P(x1, y1), *P(x2, y2)], fill=color, width=int(S * 0.02), joint="curve")

    # Add a solid center circle for better coverage
    center_radius = 0.1 + 0.05 * math.sin(math.pi * 2 * t)
    d.ellipse([
        *P(cx - center_radius, cy - center_radius),
        *P(cx + center_radius, cy + center_radius)
    ], fill=(255, 255, 255, 255))

    return img.resize((CELL, CELL), Image.LANCZOS)
