import math
import random
from PIL import Image, ImageDraw

TITLE = "Talking heads"
TAGS = ["people", "speech", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Table (rounded rectangle)
    d.rounded_rectangle([*P(0.1, 0.7), *P(0.9, 0.8)], radius=P(0.05, 0.05)[0], fill=(50, 50, 50, 255))

    # People positions
    people = [
        (0.25, 0.65, (0, 255, 255, 255)),    # Cyan
        (0.4, 0.65, (255, 0, 255, 255)),     # Magenta
        (0.6, 0.65, (255, 255, 0, 255)),     # Amber
        (0.75, 0.65, (0, 255, 0, 255))       # Lime
    ]

    # Current speaker (changes every 4 frames)
    speaker_idx = int(t * FRAMES) // 4 % len(people)

    for i, (x, y, color) in enumerate(people):
        # Head (ellipse)
        head_size = 0.08
        d.ellipse([*P(x - head_size, y - head_size), *P(x + head_size, y + head_size)], fill=color)

        # Torso (polygon)
        torso = [
            P(x - 0.04, y + head_size),
            P(x + 0.04, y + head_size),
            P(x + 0.03, y + head_size * 2.5),
            P(x - 0.03, y + head_size * 2.5)
        ]
        d.polygon(torso, fill=color)

        # Arms (thick lines with joints)
        arm_angle = math.sin(2 * math.pi * t + i) * 0.3
        shoulder = P(x, y + head_size * 0.5)
        elbow = P(x + math.sin(arm_angle) * 0.1, y + head_size * 0.5 + math.cos(arm_angle) * 0.1)
        hand = P(x + math.sin(arm_angle) * 0.2, y + head_size * 0.5 + math.cos(arm_angle) * 0.2)
        d.line([shoulder, elbow, hand], fill=color, width=int(S * 0.01), joint="curve")

        # Legs (thick lines with joints)
        leg_angle = math.sin(2 * math.pi * t + i + math.pi) * 0.2
        knee = P(x, y + head_size * 2.5 + math.cos(leg_angle) * 0.1)
        foot = P(x, y + head_size * 2.5 + math.cos(leg_angle) * 0.2)
        d.line([P(x, y + head_size * 2.5), knee, foot], fill=color, width=int(S * 0.01), joint="curve")

        # Nodding head (only for current speaker)
        if i == speaker_idx:
            nod = math.sin(4 * math.pi * t) * 0.02
            d.ellipse([*P(x - head_size, y - head_size + nod), *P(x + head_size, y + head_size + nod)], fill=color)

            # Speech bubble (dots and rounded rectangle)
            bubble_x = x + 0.1
            bubble_y = y - head_size * 1.5
            bubble_size = 0.05
            d.rounded_rectangle([*P(bubble_x - bubble_size, bubble_y - bubble_size),
                                *P(bubble_x + bubble_size, bubble_y + bubble_size)],
                               radius=P(0.02, 0.02)[0], fill=(255, 255, 255, 255))

            # Dots in bubble
            for dot in range(3):
                dot_x = bubble_x - bubble_size * 0.5 + dot * bubble_size * 0.3
                dot_y = bubble_y + math.sin(4 * math.pi * t + dot) * bubble_size * 0.2
                d.ellipse([*P(dot_x - 0.01, dot_y - 0.01), *P(dot_x + 0.01, dot_y + 0.01)], fill=(0, 0, 0, 255))

    return img.resize((CELL, CELL), Image.LANCZOS)
