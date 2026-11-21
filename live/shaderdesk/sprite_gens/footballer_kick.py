import math
import random
from PIL import Image, ImageDraw

TITLE = "Kicking Footballer"
TAGS = ["sports", "motion", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (int(x * S), int(y * S))  # Ensure integer coordinates
    rnd = random.Random(7)

    # Periodic motion parameters
    kick_phase = math.sin(2 * math.pi * t)  # -1 to 1
    kick_angle = math.pi * 0.3 * kick_phase  # 0 to 0.3π radians
    ball_height = 0.5 + 0.3 * math.sin(2 * math.pi * t)  # 0.2 to 0.8
    ball_arc = 0.5 + 0.3 * math.sin(2 * math.pi * t)  # 0.2 to 0.8

    # Player body (ellipse head + polygon torso)
    head_center = P(0.5, 0.4)
    head_radius = P(0.08, 0.1)[0]
    d.ellipse([*P(0.5 - 0.08, 0.3), *P(0.5 + 0.08, 0.5)], fill=(0, 255, 255, 255))  # cyan head

    # Torso (polygon)
    torso_points = [
        P(0.5 - 0.1, 0.5),
        P(0.5 + 0.1, 0.5),
        P(0.5 + 0.15, 0.7),
        P(0.5 - 0.15, 0.7)
    ]
    d.polygon(torso_points, fill=(255, 0, 255, 255))  # magenta torso

    # Limbs (forward kinematics)
    def draw_limb(shoulder, angle, length, color):
        elbow_x = shoulder[0] + int(length * S * math.cos(angle))
        elbow_y = shoulder[1] + int(length * S * math.sin(angle))
        d.line([shoulder, (elbow_x, elbow_y)], fill=color, width=int(0.03 * S), joint="curve")
        d.ellipse([elbow_x - int(0.03 * S), elbow_y - int(0.03 * S),
                   elbow_x + int(0.03 * S), elbow_y + int(0.03 * S)], fill=color)

    # Left leg (kicking)
    kick_length = 0.2
    kick_angle = math.pi * 0.5 + kick_angle
    draw_limb(P(0.5 - 0.1, 0.7), kick_angle, kick_length, (255, 255, 0, 255))  # amber leg

    # Right leg (counterbalance)
    draw_limb(P(0.5 + 0.1, 0.7), math.pi * 0.6, 0.2, (0, 255, 0, 255))  # lime leg

    # Ball (ellipse)
    ball_x = 0.5 + 0.2 * math.sin(2 * math.pi * t)
    ball_y = ball_height - 0.1 * ball_arc
    d.ellipse([*P(ball_x - 0.05, ball_y - 0.05), *P(ball_x + 0.05, ball_y + 0.05)], fill=(255, 255, 255, 255))  # white ball

    # Highlight rim
    d.ellipse([*P(0.5 - 0.085, 0.3 - 0.005), *P(0.5 + 0.085, 0.5 + 0.005)], outline=(255, 255, 255, 128), width=int(0.01 * S))

    return img.resize((CELL, CELL), Image.LANCZOS)
