import math
import random
from PIL import Image, ImageDraw

TITLE = "Spinning Vinyl"
TAGS = ["vinyl", "record", "grooves", "music", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rng = random.Random(7)

    # Record parameters
    record_center = (0.5, 0.5)
    record_radius = 0.35
    groove_width = 0.015
    groove_spacing = 0.03
    label_radius = 0.15

    # Tonearm parameters
    tonearm_length = 0.45
    tonearm_angle = 0.15 * math.sin(2 * math.pi * t)  # subtle sway
    tonearm_thickness = 0.02

    # Rotate the record
    record_rotation = 2 * math.pi * t

    # Draw record base
    d.ellipse([*P(record_center[0] - record_radius, record_center[1] - record_radius),
               *P(record_center[0] + record_radius, record_center[1] + record_radius)],
              fill=(0, 0, 0, 255))

    # Draw grooves (spiral pattern)
    for i in range(15):
        angle = record_rotation + i * groove_spacing
        r = record_radius - groove_width * 0.5
        x1, y1 = record_center[0] + r * math.cos(angle), record_center[1] + r * math.sin(angle)
        x2, y2 = record_center[0] + (r - groove_width) * math.cos(angle + groove_spacing), record_center[1] + (r - groove_width) * math.sin(angle + groove_spacing)
        d.line([*P(x1, y1), *P(x2, y2)], fill=(255, 255, 255, 255), width=int(S * groove_width * 0.8), joint="curve")

    # Draw label
    d.ellipse([*P(record_center[0] - label_radius, record_center[1] - label_radius),
               *P(record_center[0] + label_radius, record_center[1] + label_radius)],
              fill=(255, 0, 255, 255))  # Magenta label

    # Draw highlight streak
    highlight_angle = record_rotation + math.pi/4
    highlight_length = 0.25
    highlight_width = 0.03
    x1, y1 = record_center[0] + (record_radius - highlight_width) * math.cos(highlight_angle), record_center[1] + (record_radius - highlight_width) * math.sin(highlight_angle)
    x2, y2 = record_center[0] + (record_radius - highlight_width - highlight_length) * math.cos(highlight_angle), record_center[1] + (record_radius - highlight_width - highlight_length) * math.sin(highlight_angle)
    d.line([*P(x1, y1), *P(x2, y2)], fill=(255, 255, 0, 255), width=int(S * highlight_width * 1.5), joint="curve")

    # Draw tonearm
    tonearm_start = (record_center[0] + record_radius * math.cos(record_rotation + math.pi/2), record_center[1] + record_radius * math.sin(record_rotation + math.pi/2))
    tonearm_end = (tonearm_start[0] + tonearm_length * math.cos(tonearm_angle), tonearm_start[1] + tonearm_length * math.sin(tonearm_angle))

    # Tonearm body
    d.line([*P(*tonearm_start), *P(*tonearm_end)], fill=(0, 255, 255, 255), width=int(S * tonearm_thickness), joint="curve")

    # Tonearm needle
    needle_length = 0.08
    needle_angle = tonearm_angle + math.pi/4
    needle_end = (tonearm_end[0] + needle_length * math.cos(needle_angle), tonearm_end[1] + needle_length * math.sin(needle_angle))
    d.line([*P(*tonearm_end), *P(*needle_end)], fill=(255, 128, 0, 255), width=int(S * tonearm_thickness * 0.6), joint="curve")

    return img.resize((CELL, CELL), Image.LANCZOS)
