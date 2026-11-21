import math
import random
from PIL import Image, ImageDraw

TITLE = "Ollie Skateboarder"
TAGS = ["skate", "motion", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (int(x * S), int(y * S))  # Convert to integers

    # Board tilt and position
    tilt = math.sin(2 * math.pi * t) * 0.2
    board_y = 0.7 + tilt * 0.5
    board_width = 0.4
    board_height = 0.05

    # Draw skateboard
    d.rounded_rectangle(
        [*P(0.5 - board_width/2, board_y - board_height/2),
         *P(0.5 + board_width/2, board_y + board_height/2)],
        radius=int(P(0.02, 0.02)[0]),
        fill=(255, 255, 255, 255),
        outline=(200, 200, 200, 255),
        width=int(P(0.01, 0.01)[0])
    )

    # Body crouch/extend
    crouch = abs(math.sin(2 * math.pi * t)) * 0.15
    body_y = board_y - 0.2 - crouch

    # Head
    head_r = 0.08
    d.ellipse(
        [*P(0.5 - head_r, body_y - head_r),
         *P(0.5 + head_r, body_y + head_r)],
        fill=(255, 255, 255, 255),
        outline=(200, 200, 200, 255),
        width=int(P(0.01, 0.01)[0])
    )

    # Torso
    torso_height = 0.25 + crouch * 0.5
    d.polygon(
        [
            P(0.5 - 0.1, body_y + head_r),
            P(0.5 + 0.1, body_y + head_r),
            P(0.5 + 0.1, body_y + head_r + torso_height),
            P(0.5 - 0.1, body_y + head_r + torso_height)
        ],
        fill=(255, 255, 255, 255),
        outline=(200, 200, 200, 255),
        width=int(P(0.01, 0.01)[0])
    )

    # Arms
    arm_angle = math.sin(2 * math.pi * t) * 0.3
    arm_length = 0.2
    shoulder_y = body_y + head_r + 0.05
    elbow_x = 0.5 + math.cos(arm_angle) * arm_length * 0.5
    elbow_y = shoulder_y + math.sin(arm_angle) * arm_length * 0.5
    d.line(
        [P(0.5, shoulder_y), P(elbow_x, elbow_y)],
        fill=(255, 255, 255, 255),
        width=int(P(0.02, 0.02)[0]),
        joint="curve"
    )
    d.line(
        [P(elbow_x, elbow_y), P(elbow_x + math.cos(arm_angle) * arm_length * 0.5, elbow_y + math.sin(arm_angle) * arm_length * 0.5)],
        fill=(255, 255, 255, 255),
        width=int(P(0.02, 0.02)[0]),
        joint="curve"
    )

    # Legs
    leg_angle = math.sin(2 * math.pi * t) * 0.5
    leg_length = 0.3
    hip_y = body_y + head_r + torso_height
    knee_x = 0.5 + math.cos(leg_angle) * leg_length * 0.5
    knee_y = hip_y + math.sin(leg_angle) * leg_length * 0.5
    d.line(
        [P(0.5, hip_y), P(knee_x, knee_y)],
        fill=(255, 255, 255, 255),
        width=int(P(0.03, 0.03)[0]),
        joint="curve"
    )
    d.line(
        [P(knee_x, knee_y), P(knee_x + math.cos(leg_angle) * leg_length * 0.5, knee_y + math.sin(leg_angle) * leg_length * 0.5)],
        fill=(255, 255, 255, 255),
        width=int(P(0.03, 0.03)[0]),
        joint="curve"
    )

    # Highlight
    d.ellipse(
        [*P(0.5 - head_r * 0.3, body_y - head_r * 0.3),
         *P(0.5 + head_r * 0.3, body_y + head_r * 0.3)],
        fill=(255, 255, 255, 128),
        outline=None
    )

    return img.resize((CELL, CELL), Image.LANCZOS)
