import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon Crowd Wave"
TAGS = ["crowd", "wave", "neon", "dance"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (int(x * S), int(y * S))  # Convert to integers
    rnd = random.Random(7)

    # Wave parameters
    wave_amp = 0.15
    wave_freq = 2
    wave_offset = 0.2

    # Draw crowd
    for i in range(7):
        # Head and shoulders
        x = 0.1 + i * 0.14
        y = 0.7 + wave_amp * math.sin(2 * math.pi * (wave_freq * t + i * wave_offset))

        # Head (ellipse)
        head_w = 0.08
        head_h = 0.12
        d.ellipse([*P(x - head_w/2, y - head_h/2), *P(x + head_w/2, y + head_h/2)],
                 fill=(0, 255, 255, 255), outline=(255, 255, 255, 200), width=int(S*0.005))

        # Torso (polygon)
        torso_w = 0.06
        torso_h = 0.15
        torso_points = [
            P(x - torso_w/2, y + head_h/2),
            P(x + torso_w/2, y + head_h/2),
            P(x + torso_w/2, y + head_h/2 + torso_h),
            P(x - torso_w/2, y + head_h/2 + torso_h)
        ]
        d.polygon(torso_points, fill=(255, 0, 255, 255), outline=(255, 255, 255, 200), width=int(S*0.005))

        # Arms (waving)
        arm_len = 0.12
        arm_angle = 0.5 + 0.5 * math.sin(2 * math.pi * (wave_freq * t + i * wave_offset + 0.5))
        elbow_x = x + arm_len * math.cos(arm_angle)
        elbow_y = y + head_h/2 + arm_len * math.sin(arm_angle)

        # Left arm
        d.line([*P(x - torso_w/2, y + head_h/2), *P(elbow_x, elbow_y)],
              fill=(255, 255, 0, 255), width=int(S*0.01), joint="curve")
        d.line([*P(elbow_x, elbow_y), *P(elbow_x - 0.05, elbow_y + 0.08)],
              fill=(255, 255, 0, 255), width=int(S*0.01), joint="curve")

        # Right arm
        d.line([*P(x + torso_w/2, y + head_h/2), *P(elbow_x, elbow_y)],
              fill=(0, 255, 0, 255), width=int(S*0.01), joint="curve")
        d.line([*P(elbow_x, elbow_y), *P(elbow_x + 0.05, elbow_y + 0.08)],
              fill=(0, 255, 0, 255), width=int(S*0.01), joint="curve")

        # Phone-like light (random position)
        light_x = x + rnd.uniform(-0.03, 0.03)
        light_y = y + head_h/2 + rnd.uniform(0.02, 0.05)
        d.ellipse([*P(light_x - 0.015, light_y - 0.015), *P(light_x + 0.015, light_y + 0.015)],
                 fill=(255, 255, 255, 200), outline=(255, 255, 255, 150), width=int(S*0.003))

    return img.resize((CELL, CELL), Image.LANCZOS)
