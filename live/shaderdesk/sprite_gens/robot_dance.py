import math
import random
from PIL import Image, ImageDraw

TITLE = "Dancing Robot"
TAGS = ["robot", "dance", "neon", "vector"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rnd = random.Random(7)

    # Robot body
    body_color = (0, 255, 255, 255)  # Cyan
    head_color = (255, 0, 255, 255)  # Magenta
    arm_color = (255, 255, 0, 255)   # Amber
    leg_color = (0, 255, 0, 255)     # Lime

    # Body (centered, boxy)
    body_width = 0.4
    body_height = 0.6
    body_x = 0.5 - body_width/2
    body_y = 0.5 - body_height/2
    d.rounded_rectangle([*P(body_x, body_y), *P(body_x + body_width, body_y + body_height)], radius=0.05*S, fill=body_color)

    # Head (top of body)
    head_size = 0.2
    head_x = 0.5 - head_size/2
    head_y = body_y - head_size * 1.2
    d.ellipse([*P(head_x, head_y), *P(head_x + head_size, head_y + head_size)], fill=head_color)

    # Antenna (blinking light)
    antenna_length = 0.15
    antenna_x = 0.5
    antenna_y = head_y - antenna_length
    d.line([*P(antenna_x, head_y), *P(antenna_x, antenna_y)], fill=body_color, width=int(0.02*S), joint="curve")

    # Blinking light (pulsing)
    light_size = 0.05 + 0.03 * math.sin(2 * math.pi * 3 * t)
    light_color = (255, 255, 255, int(255 * (0.5 + 0.5 * math.sin(2 * math.pi * 2 * t))))
    d.ellipse([*P(antenna_x - light_size/2, antenna_y - light_size/2),
               *P(antenna_x + light_size/2, antenna_y + light_size/2)], fill=light_color)

    # Arms (alternating poses)
    arm_length = 0.3
    arm_width = 0.03
    shoulder_y = body_y + body_height * 0.3
    elbow_angle = math.pi/2 + 0.5 * math.sin(2 * math.pi * t)

    # Left arm
    left_shoulder_x = body_x - arm_width/2
    left_elbow_x = left_shoulder_x + arm_length * math.cos(elbow_angle)
    left_elbow_y = shoulder_y + arm_length * math.sin(elbow_angle)
    d.line([*P(left_shoulder_x, shoulder_y), *P(left_elbow_x, left_elbow_y)], fill=arm_color, width=int(arm_width*S), joint="curve")

    # Right arm (opposite pose)
    right_shoulder_x = body_x + body_width + arm_width/2
    right_elbow_x = right_shoulder_x - arm_length * math.cos(elbow_angle)
    right_elbow_y = shoulder_y + arm_length * math.sin(elbow_angle)
    d.line([*P(right_shoulder_x, shoulder_y), *P(right_elbow_x, right_elbow_y)], fill=arm_color, width=int(arm_width*S), joint="curve")

    # Legs (stepping)
    leg_length = 0.3
    leg_width = 0.04
    hip_y = body_y + body_height
    step_offset = 0.1 * math.sin(2 * math.pi * t)

    # Left leg
    left_hip_x = body_x + body_width * 0.3
    left_knee_x = left_hip_x + step_offset
    left_knee_y = hip_y + leg_length * 0.5
    d.line([*P(left_hip_x, hip_y), *P(left_knee_x, left_knee_y)], fill=leg_color, width=int(leg_width*S), joint="curve")

    # Right leg
    right_hip_x = body_x + body_width * 0.7
    right_knee_x = right_hip_x - step_offset
    right_knee_y = hip_y + leg_length * 0.5
    d.line([*P(right_hip_x, hip_y), *P(right_knee_x, right_knee_y)], fill=leg_color, width=int(leg_width*S), joint="curve")

    # Highlight rim
    d.rounded_rectangle([*P(body_x, body_y), *P(body_x + body_width, body_y + body_height)], radius=0.05*S,
                        outline=(255, 255, 255, 128), width=int(0.02*S))

    return img.resize((CELL, CELL), Image.LANCZOS)
