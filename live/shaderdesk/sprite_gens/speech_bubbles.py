import math
import random
from PIL import Image, ImageDraw

TITLE = "Speech Bubbles"
TAGS = ["neon", "abstract", "animated"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (int(x * S), int(y * S))  # Ensure integer coordinates

    # Colors
    colors = [
        (0, 255, 255, 255),    # Cyan
        (255, 0, 255, 255),    # Magenta
        (255, 255, 0, 255),    # Amber
        (0, 255, 0, 255),     # Lime
        (255, 255, 255, 255)  # White
    ]

    # Speech bubble parameters
    bubble_sizes = [0.25, 0.35, 0.45]
    bubble_positions = [(0.3, 0.4), (0.7, 0.6), (0.5, 0.3)]
    bubble_phases = [0, 0.33, 0.66]  # Phase offsets for sequential popping

    for i, (size, (x, y), phase) in enumerate(zip(bubble_sizes, bubble_positions, bubble_phases)):
        # Calculate pop animation (0 to 1 and back)
        pop_t = (math.sin(2 * math.pi * (t + phase)) + 1) / 2
        current_size = size * (0.7 + 0.3 * pop_t)

        # Draw bubble
        d.rounded_rectangle(
            [P(x - current_size, y - current_size), P(x + current_size, y + current_size)],
            radius=int(current_size * 0.3 * S),  # Convert to integer
            fill=colors[i],
            outline=colors[-1],
            width=int(0.01 * S)  # Convert to integer
        )

        # Draw animated dots inside bubble
        dot_count = 3
        dot_radius = current_size * 0.1
        for j in range(dot_count):
            # Calculate dot position with phase offset
            angle = 2 * math.pi * (j / dot_count + t * (1 + i * 0.5))
            dot_x = x + math.cos(angle) * current_size * 0.6
            dot_y = y + math.sin(angle) * current_size * 0.6

            # Draw dot with slight pulsing
            pulse = 0.8 + 0.2 * math.sin(4 * math.pi * t + i * math.pi)
            d.ellipse(
                [P(dot_x - dot_radius * pulse, dot_y - dot_radius * pulse),
                 P(dot_x + dot_radius * pulse, dot_y + dot_radius * pulse)],
                fill=colors[(i + 1) % len(colors)]
            )

    return img.resize((CELL, CELL), Image.LANCZOS)
