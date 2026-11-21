import math
import random
from PIL import Image, ImageDraw

TITLE = "Dribbling Soccer Player"
TAGS = ["sports", "motion", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Periodic motion parameters
    run_cycle = math.sin(2 * math.pi * 2 * t)  # 2 full cycles per animation
    ball_bounce = abs(math.sin(2 * math.pi * 4 * t))  # 4 bounces per animation

    # Player body (neon cyan)
    d.ellipse([*P(0.4, 0.3), *P(0.6, 0.7)], fill=(0, 255, 255, 200))  # Torso
    d.ellipse([*P(0.45, 0.2), *P(0.55, 0.3)], fill=(0, 255, 255, 200))  # Head

    # Arms (neon magenta)
    arm_angle = 0.3 * run_cycle
    d.line([*P(0.5, 0.4), *P(0.5 + 0.15 * math.cos(arm_angle), 0.4 + 0.15 * math.sin(arm_angle))],
           fill=(255, 0, 255, 200), width=int(S * 0.02), joint="curve")
    d.line([*P(0.5, 0.4), *P(0.5 - 0.15 * math.cos(arm_angle), 0.4 + 0.15 * math.sin(arm_angle))],
           fill=(255, 0, 255, 200), width=int(S * 0.02), joint="curve")

    # Legs (neon lime)
    leg_angle = 0.5 * run_cycle
    d.line([*P(0.5, 0.7), *P(0.5 + 0.15 * math.cos(leg_angle), 0.7 + 0.15 * math.sin(leg_angle))],
           fill=(50, 255, 50, 200), width=int(S * 0.03), joint="curve")
    d.line([*P(0.5, 0.7), *P(0.5 - 0.15 * math.cos(leg_angle), 0.7 + 0.15 * math.sin(leg_angle))],
           fill=(50, 255, 50, 200), width=int(S * 0.03), joint="curve")

    # Ball (neon amber)
    ball_y = 0.7 + 0.1 * ball_bounce
    ball_x = 0.5 + 0.1 * run_cycle
    d.ellipse([*P(ball_x - 0.03, ball_y - 0.03), *P(ball_x + 0.03, ball_y + 0.03)],
              fill=(255, 192, 0, 200))

    # Highlight rim
    d.ellipse([*P(0.42, 0.22), *P(0.58, 0.68)], outline=(255, 255, 255, 100), width=int(S * 0.01))

    return img.resize((CELL, CELL), Image.LANCZOS)
