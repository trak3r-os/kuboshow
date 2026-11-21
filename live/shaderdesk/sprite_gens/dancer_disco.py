import math
import random
from PIL import Image, ImageDraw

TITLE = "Disco Dancer"
TAGS = ["dancer", "disco", "neon", "vector"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rnd = random.Random(7)

    # Periodic motion parameters
    hip_sway = math.sin(2 * math.pi * t) * 0.05
    leg_shift = math.sin(2 * math.pi * 2 * t) * 0.03
    arm_angle = math.sin(2 * math.pi * t) * 0.4
    sparkle_rot = math.sin(2 * math.pi * 3 * t) * 0.1

    # Body parts
    head_center = (0.5, 0.4)
    head_radius = 0.1
    torso_points = [
        (0.5 - 0.15 + hip_sway, 0.5),
        (0.5 + 0.15 + hip_sway, 0.5),
        (0.5 + 0.1, 0.7),
        (0.5 - 0.1, 0.7)
    ]

    # Draw body
    d.ellipse([*P(head_center[0] - head_radius, head_center[1] - head_radius),
               *P(head_center[0] + head_radius, head_center[1] + head_radius)],
              fill=(255, 255, 255, 255))
    d.polygon([P(*p) for p in torso_points], fill=(255, 0, 255, 255))

    # Arms
    upper_arm_len = 0.2
    lower_arm_len = 0.15

    # Right arm (up)
    shoulder_r = (0.5 - 0.1 + hip_sway, 0.55)
    elbow_r = (
        shoulder_r[0] + upper_arm_len * math.cos(arm_angle),
        shoulder_r[1] + upper_arm_len * math.sin(arm_angle)
    )
    wrist_r = (
        elbow_r[0] + lower_arm_len * math.cos(arm_angle + 0.3),
        elbow_r[1] + lower_arm_len * math.sin(arm_angle + 0.3)
    )
    d.line([P(*shoulder_r), P(*elbow_r), P(*wrist_r)],
           fill=(0, 255, 255, 255), width=int(S * 0.02), joint="curve")

    # Left arm (down)
    shoulder_l = (0.5 + 0.1 + hip_sway, 0.55)
    elbow_l = (
        shoulder_l[0] + upper_arm_len * math.cos(-arm_angle),
        shoulder_l[1] + upper_arm_len * math.sin(-arm_angle)
    )
    wrist_l = (
        elbow_l[0] + lower_arm_len * math.cos(-arm_angle - 0.3),
        elbow_l[1] + lower_arm_len * math.sin(-arm_angle - 0.3)
    )
    d.line([P(*shoulder_l), P(*elbow_l), P(*wrist_l)],
           fill=(255, 255, 0, 255), width=int(S * 0.02), joint="curve")

    # Legs
    leg_len = 0.25
    d.line([P(0.5 - 0.1 + hip_sway + leg_shift, 0.7),
            P(0.5 - 0.1 + hip_sway + leg_shift, 0.9)],
           fill=(0, 255, 0, 255), width=int(S * 0.03), joint="curve")
    d.line([P(0.5 + 0.1 + hip_sway - leg_shift, 0.7),
            P(0.5 + 0.1 + hip_sway - leg_shift, 0.9)],
           fill=(255, 0, 0, 255), width=int(S * 0.03), joint="curve")

    # Sparkles near right hand
    sparkle_size = 0.03
    for _ in range(3):
        x = wrist_r[0] + rnd.uniform(-0.05, 0.05) + sparkle_rot
        y = wrist_r[1] + rnd.uniform(-0.05, 0.05)
        d.ellipse([*P(x - sparkle_size, y - sparkle_size),
                   *P(x + sparkle_size, y + sparkle_size)],
                  fill=(255, 255, 255, 255))

    return img.resize((CELL, CELL), Image.LANCZOS)
