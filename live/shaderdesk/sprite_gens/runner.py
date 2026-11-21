import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon Jogger"
TAGS = ["motion", "neon", "vector", "cyclic"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rnd = random.Random(7)

    # Colors
    neon_cyan = (0, 255, 255, 255)
    neon_magenta = (255, 0, 255, 255)
    neon_amber = (255, 191, 0, 255)
    neon_lime = (128, 255, 0, 255)
    neon_white = (255, 255, 255, 255)

    # Jogger parameters
    head_radius = 0.08
    torso_height = 0.25
    arm_length = 0.2
    leg_length = 0.25
    stride = 0.15

    # Body position (bobbing)
    bob = 0.02 * math.sin(math.pi * 2 * t)
    body_y = 0.5 + bob

    # Head
    head_x = 0.5
    head_y = body_y - torso_height / 2 - head_radius
    d.ellipse([*P(head_x - head_radius, head_y - head_radius),
               *P(head_x + head_radius, head_y + head_radius)], fill=neon_cyan)

    # Torso
    torso_top = body_y - torso_height / 2
    torso_bottom = body_y + torso_height / 2
    d.polygon([
        *P(0.45, torso_top),
        *P(0.55, torso_top),
        *P(0.55, torso_bottom),
        *P(0.45, torso_bottom)
    ], fill=neon_magenta)

    # Arms (swinging)
    arm_angle = 0.4 * math.sin(math.pi * 2 * t)
    shoulder_y = body_y - torso_height / 4
    elbow_x = 0.5 + arm_length * math.cos(arm_angle)
    elbow_y = shoulder_y + arm_length * math.sin(arm_angle)
    d.line([*P(0.5, shoulder_y), *P(elbow_x, elbow_y)], fill=neon_amber, width=int(0.03 * S), joint="curve")
    d.line([*P(elbow_x, elbow_y), *P(elbow_x + 0.1 * math.cos(arm_angle + 0.5), elbow_y + 0.1 * math.sin(arm_angle + 0.5))],
           fill=neon_amber, width=int(0.03 * S), joint="curve")

    # Legs (running cycle)
    leg_angle = 0.6 * math.sin(math.pi * 2 * t)
    hip_y = body_y + torso_height / 4
    knee_x = 0.5 + leg_length * math.cos(leg_angle)
    knee_y = hip_y + leg_length * math.sin(leg_angle)
    d.line([*P(0.5, hip_y), *P(knee_x, knee_y)], fill=neon_lime, width=int(0.04 * S), joint="curve")
    d.line([*P(knee_x, knee_y), *P(knee_x + 0.1 * math.cos(leg_angle + 0.5), knee_y + 0.1 * math.sin(leg_angle + 0.5))],
           fill=neon_lime, width=int(0.04 * S), joint="curve")

    # Speed lines (behind)
    for i in range(3):
        line_x = 0.5 - 0.1 * (i + 1) - 0.05 * math.sin(math.pi * 2 * t)
        line_y = body_y + 0.1 * math.sin(math.pi * 2 * (t + i * 0.2))
        d.line([*P(line_x, line_y), *P(line_x + 0.05, line_y)], fill=neon_white, width=int(0.01 * S))

    return img.resize((CELL, CELL), Image.LANCZOS)
