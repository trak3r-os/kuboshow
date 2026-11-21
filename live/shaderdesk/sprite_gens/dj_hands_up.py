import math
import random
from PIL import Image, ImageDraw

TITLE = "Pumping DJ"
TAGS = ["dj", "music", "neon", "vector"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Colors
    neon_cyan = (0, 255, 255, 255)
    neon_magenta = (255, 0, 255, 255)
    neon_amber = (255, 191, 0, 255)
    neon_lime = (128, 255, 0, 255)
    neon_white = (255, 255, 255, 255)

    # Body parameters
    body_width = 0.3
    body_height = 0.5
    head_radius = 0.12
    arm_length = 0.35
    arm_thickness = 0.03
    head_bob = 0.05 * math.sin(math.pi * 2 * 3 * t)  # 3x frequency for head bob

    # Body position (centered with bounce)
    body_y = 0.5 + 0.05 * math.sin(math.pi * 2 * t)  # Body bounces up and down
    head_y = body_y - body_height/2 - head_radius + head_bob

    # Head (ellipse)
    d.ellipse([*P(0.5 - head_radius, head_y - head_radius),
               *P(0.5 + head_radius, head_y + head_radius)],
              fill=neon_cyan)

    # Torso (rounded rectangle)
    torso_top = head_y + head_radius
    torso_bottom = body_y + body_height/2
    d.rounded_rectangle([*P(0.5 - body_width/2, torso_top),
                        *P(0.5 + body_width/2, torso_bottom)],
                       radius=0.05 * S,
                       fill=neon_magenta)

    # Arms (alternating pump)
    left_arm_angle = math.pi/4 + 0.3 * math.sin(math.pi * 2 * t)
    right_arm_angle = math.pi/4 + 0.3 * math.sin(math.pi * 2 * t + math.pi)  # 180° out of phase

    # Left arm (pumps up when right is down)
    left_shoulder = (0.5 - body_width/3, torso_top + 0.05)
    left_elbow = (left_shoulder[0] + arm_length * math.cos(left_arm_angle),
                 left_shoulder[1] + arm_length * math.sin(left_arm_angle))
    left_hand = (left_elbow[0] + arm_length * math.cos(left_arm_angle + math.pi/4),
                left_elbow[1] + arm_length * math.sin(left_arm_angle + math.pi/4))

    # Right arm (pumps up when left is down)
    right_shoulder = (0.5 + body_width/3, torso_top + 0.05)
    right_elbow = (right_shoulder[0] + arm_length * math.cos(right_arm_angle),
                  right_shoulder[1] + arm_length * math.sin(right_arm_angle))
    right_hand = (right_elbow[0] + arm_length * math.cos(right_arm_angle - math.pi/4),
                 right_elbow[1] + arm_length * math.sin(right_arm_angle - math.pi/4))

    # Draw arms as thick lines with rounded joints
    d.line([*P(*left_shoulder), *P(*left_elbow), *P(*left_hand)],
           fill=neon_amber, width=int(arm_thickness * S), joint="curve")
    d.line([*P(*right_shoulder), *P(*right_elbow), *P(*right_hand)],
           fill=neon_lime, width=int(arm_thickness * S), joint="curve")

    # Headphones (simple circles)
    d.ellipse([*P(0.5 - head_radius * 0.8, head_y - head_radius * 0.2),
               *P(0.5 - head_radius * 0.4, head_y + head_radius * 0.2)],
              fill=neon_white)
    d.ellipse([*P(0.5 + head_radius * 0.4, head_y - head_radius * 0.2),
               *P(0.5 + head_radius * 0.8, head_y + head_radius * 0.2)],
              fill=neon_white)

    # Highlight (white rim)
    d.ellipse([*P(0.5 - head_radius * 1.1, head_y - head_radius * 1.1),
               *P(0.5 + head_radius * 1.1, head_y + head_radius * 1.1)],
              outline=neon_white, width=int(0.02 * S))

    return img.resize((CELL, CELL), Image.LANCZOS)
