import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon Grid Dancers"
TAGS = ["neon", "grid", "dancers", "wave", "loop"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rng = random.Random(7)

    # Grid parameters
    grid_size = 2
    cell_size = 0.45
    margin = 0.05
    border = 0.02

    # Colors
    neon_colors = [
        (0, 255, 255, 255),    # Cyan
        (255, 0, 255, 255),    # Magenta
        (255, 255, 0, 255),    # Amber
        (0, 255, 0, 255),     # Lime
        (255, 255, 255, 255)   # White
    ]

    # Draw grid
    for i in range(grid_size):
        for j in range(grid_size):
            # Calculate grid position
            x = margin + i * (cell_size + margin)
            y = margin + j * (cell_size + margin)

            # Choose color for this cell
            color_idx = (i + j) % len(neon_colors)
            color = neon_colors[color_idx]

            # Add glow to one cell (cycle through grid)
            glow_idx = int(t * grid_size * grid_size) % (grid_size * grid_size)
            if glow_idx == i * grid_size + j:
                glow_color = (color[0], color[1], color[2], int(200 + 55 * math.sin(4 * math.pi * t)))
            else:
                glow_color = (color[0], color[1], color[2], 200)

            # Draw rounded rectangle background
            d.rounded_rectangle(
                [*P(x, y), *P(x + cell_size, y + cell_size)],
                radius=int(0.05 * S),
                fill=glow_color,
                outline=(255, 255, 255, 128),
                width=int(0.01 * S)
            )

            # Draw person silhouette
            head_size = 0.15 * cell_size
            body_height = 0.3 * cell_size
            arm_length = 0.2 * cell_size
            leg_length = 0.25 * cell_size

            # Head position (bobbing)
            head_y = y + 0.1 * cell_size + 0.02 * cell_size * math.sin(2 * math.pi * t + i + j)

            # Draw head
            d.ellipse(
                [*P(x + 0.5 * cell_size - head_size/2, head_y - head_size/2),
                 *P(x + 0.5 * cell_size + head_size/2, head_y + head_size/2)],
                fill=(0, 0, 0, 255)
            )

            # Draw body
            body_points = [
                P(x + 0.5 * cell_size, head_y + head_size/2),
                P(x + 0.4 * cell_size, head_y + head_size/2 + body_height),
                P(x + 0.6 * cell_size, head_y + head_size/2 + body_height)
            ]
            d.polygon(body_points, fill=(0, 0, 0, 255))

            # Calculate arm angles (waving)
            arm_angle = 0.3 * math.sin(2 * math.pi * t + i + j)
            left_arm_angle = arm_angle
            right_arm_angle = -arm_angle

            # Draw arms
            shoulder_y = head_y + head_size/2 + 0.1 * body_height
            elbow_y = shoulder_y + 0.5 * arm_length

            # Left arm
            left_shoulder = P(x + 0.45 * cell_size, shoulder_y)
            left_elbow = (
                left_shoulder[0] + arm_length * math.sin(left_arm_angle),
                left_shoulder[1] + arm_length * math.cos(left_arm_angle)
            )
            left_hand = (
                left_elbow[0] + arm_length * math.sin(left_arm_angle + 0.2),
                left_elbow[1] + arm_length * math.cos(left_arm_angle + 0.2)
            )

            # Right arm
            right_shoulder = P(x + 0.55 * cell_size, shoulder_y)
            right_elbow = (
                right_shoulder[0] + arm_length * math.sin(right_arm_angle),
                right_shoulder[1] + arm_length * math.cos(right_arm_angle)
            )
            right_hand = (
                right_elbow[0] + arm_length * math.sin(right_arm_angle - 0.2),
                right_elbow[1] + arm_length * math.cos(right_arm_angle - 0.2)
            )

            # Draw arms with rounded joints
            d.line([left_shoulder, left_elbow, left_hand], fill=(0, 0, 0, 255), width=int(0.02 * S), joint="curve")
            d.line([right_shoulder, right_elbow, right_hand], fill=(0, 0, 0, 255), width=int(0.02 * S), joint="curve")

            # Draw legs (bouncing)
            leg_angle = 0.2 * math.sin(2 * math.pi * t + i + j + math.pi/2)
            hip_y = head_y + head_size/2 + body_height

            # Left leg
            left_hip = P(x + 0.45 * cell_size, hip_y)
            left_knee = (
                left_hip[0] + leg_length * math.sin(leg_angle),
                left_hip[1] + leg_length * math.cos(leg_angle)
            )
            left_foot = (
                left_knee[0] + leg_length * math.sin(leg_angle + 0.1),
                left_knee[1] + leg_length * math.cos(leg_angle + 0.1)
            )

            # Right leg
            right_hip = P(x + 0.55 * cell_size, hip_y)
            right_knee = (
                right_hip[0] + leg_length * math.sin(-leg_angle),
                right_hip[1] + leg_length * math.cos(-leg_angle)
            )
            right_foot = (
                right_knee[0] + leg_length * math.sin(-leg_angle - 0.1),
                right_knee[1] + leg_length * math.cos(-leg_angle - 0.1)
            )

            # Draw legs with rounded joints
            d.line([left_hip, left_knee, left_foot], fill=(0, 0, 0, 255), width=int(0.02 * S), joint="curve")
            d.line([right_hip, right_knee, right_foot], fill=(0, 0, 0, 255), width=int(0.02 * S), joint="curve")

    return img.resize((CELL, CELL), Image.LANCZOS)
