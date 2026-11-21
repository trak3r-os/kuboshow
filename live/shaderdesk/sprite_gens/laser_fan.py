import math
import random
from PIL import Image, ImageDraw

TITLE = "Laser Fan"
TAGS = ["neon", "motion", "fan", "laser"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Fan center and sweep angle
    center_x = 0.5
    center_y = 0.8
    sweep_angle = math.sin(2 * math.pi * 2 * t) * 0.4  # Sweep left/right

    # Fan beams
    num_beams = 7
    beam_length = 0.6
    beam_width = 0.01
    glow_width = 0.03

    for i in range(num_beams):
        angle = sweep_angle + (i - (num_beams - 1) / 2) * 0.1
        end_x = center_x + beam_length * math.sin(angle)
        end_y = center_y - beam_length * math.cos(angle)

        # Glow (outer)
        d.line([*P(center_x, center_y), *P(end_x, end_y)],
               fill=(255, 255, 255, 128), width=int(glow_width * S), joint="curve")

        # Core beam
        d.line([*P(center_x, center_y), *P(end_x, end_y)],
               fill=(0, 255, 255, 255), width=int(beam_width * S), joint="curve")

    # Center glow
    d.ellipse([*P(center_x - 0.05, center_y - 0.05), *P(center_x + 0.05, center_y + 0.05)],
              fill=(255, 0, 255, 200))

    return img.resize((CELL, CELL), Image.LANCZOS)
