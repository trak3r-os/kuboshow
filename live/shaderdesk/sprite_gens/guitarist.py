import math
import random
from PIL import Image, ImageDraw

TITLE = "Neon Guitarist"
TAGS = ["music", "dance", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Colors
    CYAN = (0, 255, 255, 255)
    MAGENTA = (255, 0, 255, 255)
    AMBER = (255, 191, 0, 255)
    LIME = (128, 255, 0, 255)
    WHITE = (255, 255, 255, 255)

    # Body parameters
    body_width = 0.25
    body_height = 0.5
    body_x = 0.5
    body_y = 0.6

    # Head (ellipse)
    head_radius = 0.12
    head_x = body_x
    head_y = body_y - body_height * 0.6
    d.ellipse([*P(head_x - head_radius, head_y - head_radius),
               *P(head_x + head_radius, head_y + head_radius)], fill=WHITE)

    # Torso (rounded rectangle)
    torso_top = body_y - body_height * 0.4
    d.rounded_rectangle([*P(body_x - body_width * 0.5, torso_top),
                         *P(body_x + body_width * 0.5, body_y)],
                        radius=S * 0.05, fill=CYAN)

    # Legs (wide stance)
    leg_length = 0.3
    leg_width = 0.08
    leg_angle = math.pi * 0.1
    leg_x_offset = body_width * 0.4

    # Left leg
    leg1_start = (body_x - leg_x_offset, body_y)
    leg1_end = (leg1_start[0] + math.sin(leg_angle) * leg_length,
                leg1_start[1] + math.cos(leg_angle) * leg_length)
    d.line([*P(*leg1_start), *P(*leg1_end)], fill=MAGENTA, width=int(S * 0.03), joint="curve")

    # Right leg
    leg2_start = (body_x + leg_x_offset, body_y)
    leg2_end = (leg2_start[0] - math.sin(leg_angle) * leg_length,
                leg2_start[1] + math.cos(leg_angle) * leg_length)
    d.line([*P(*leg2_start), *P(*leg2_end)], fill=MAGENTA, width=int(S * 0.03), joint="curve")

    # Guitar neck
    guitar_neck_width = 0.3
    guitar_neck_height = 0.05
    guitar_neck_x = body_x + body_width * 0.6
    guitar_neck_y = body_y - body_height * 0.2
    d.rounded_rectangle([*P(guitar_neck_x - guitar_neck_width * 0.5, guitar_neck_y - guitar_neck_height * 0.5),
                         *P(guitar_neck_x + guitar_neck_width * 0.5, guitar_neck_y + guitar_neck_height * 0.5)],
                        radius=S * 0.02, fill=AMBER)

    # Guitar body
    guitar_body_width = 0.4
    guitar_body_height = 0.2
    guitar_body_x = guitar_neck_x
    guitar_body_y = guitar_neck_y + guitar_neck_height * 0.5 + guitar_body_height * 0.5
    d.rounded_rectangle([*P(guitar_body_x - guitar_body_width * 0.5, guitar_body_y - guitar_body_height * 0.5),
                         *P(guitar_body_x + guitar_body_width * 0.5, guitar_body_y + guitar_body_height * 0.5)],
                        radius=S * 0.03, fill=LIME)

    # Strumming arm (forward kinematics)
    shoulder_x = body_x + body_width * 0.5
    shoulder_y = torso_top
    upper_arm_length = 0.25
    lower_arm_length = 0.25

    # Arm angles (periodic motion)
    strum_angle = math.pi * 2 * t
    upper_arm_angle = math.pi * 0.3 + math.sin(strum_angle) * math.pi * 0.2
    lower_arm_angle = math.pi * 0.5 + math.sin(strum_angle * 2) * math.pi * 0.3

    # Upper arm
    elbow_x = shoulder_x + math.cos(upper_arm_angle) * upper_arm_length
    elbow_y = shoulder_y + math.sin(upper_arm_angle) * upper_arm_length
    d.line([*P(shoulder_x, shoulder_y), *P(elbow_x, elbow_y)], fill=WHITE, width=int(S * 0.04), joint="curve")

    # Lower arm (with hand)
    hand_x = elbow_x + math.cos(upper_arm_angle + lower_arm_angle) * lower_arm_length
    hand_y = elbow_y + math.sin(upper_arm_angle + lower_arm_angle) * lower_arm_length
    d.line([*P(elbow_x, elbow_y), *P(hand_x, hand_y)], fill=WHITE, width=int(S * 0.04), joint="curve")

    # Hand (ellipse)
    d.ellipse([*P(hand_x - 0.03, hand_y - 0.03), *P(hand_x + 0.03, hand_y + 0.03)], fill=WHITE)

    # Head banging (periodic motion)
    bang_angle = math.sin(math.pi * 4 * t) * math.pi * 0.1
    bang_head_x = head_x + math.sin(bang_angle) * head_radius * 0.5
    bang_head_y = head_y + math.cos(bang_angle) * head_radius * 0.5
    d.ellipse([*P(bang_head_x - head_radius * 0.3, bang_head_y - head_radius * 0.3),
               *P(bang_head_x + head_radius * 0.3, bang_head_y + head_radius * 0.3)], fill=WHITE)

    return img.resize((CELL, CELL), Image.LANCZOS)
