import math
import random
from PIL import Image, ImageDraw

TITLE = "Goalkeeper Ready"
TAGS = ["sports", "action", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Periodic sway and jump
    sway = math.sin(2 * math.pi * t) * 0.15
    jump = math.sin(2 * math.pi * 2 * t) * 0.08

    # Body parts
    head_center = (0.5 + sway, 0.4 + jump)
    head_radius = 0.12
    torso_height = 0.3
    torso_width = 0.2

    # Head (ellipse)
    d.ellipse([*P(head_center[0] - head_radius, head_center[1] - head_radius),
                *P(head_center[0] + head_radius, head_center[1] + head_radius)],
               fill=(0, 255, 255, 255))  # Cyan

    # Torso (rectangle)
    torso_top = head_center[1] + head_radius
    d.rectangle([*P(head_center[0] - torso_width/2, torso_top),
                 *P(head_center[0] + torso_width/2, torso_top + torso_height)],
                fill=(255, 0, 255, 255))  # Magenta

    # Arms (forward kinematics)
    arm_length = 0.25
    shoulder_angle = math.sin(2 * math.pi * t) * 0.8
    elbow_angle = math.sin(2 * math.pi * t + math.pi) * 0.6

    # Left arm
    shoulder_left = (head_center[0] - torso_width/2, torso_top)
    elbow_left = (shoulder_left[0] + math.cos(shoulder_angle) * arm_length/2,
                  shoulder_left[1] + math.sin(shoulder_angle) * arm_length/2)
    hand_left = (elbow_left[0] + math.cos(elbow_angle) * arm_length/2,
                 elbow_left[1] + math.sin(elbow_angle) * arm_length/2)

    # Right arm
    shoulder_right = (head_center[0] + torso_width/2, torso_top)
    elbow_right = (shoulder_right[0] + math.cos(math.pi - shoulder_angle) * arm_length/2,
                   shoulder_right[1] + math.sin(math.pi - shoulder_angle) * arm_length/2)
    hand_right = (elbow_right[0] + math.cos(math.pi - elbow_angle) * arm_length/2,
                  elbow_right[1] + math.sin(math.pi - elbow_angle) * arm_length/2)

    # Draw arms with rounded joints
    d.line([*P(*shoulder_left), *P(*elbow_left), *P(*hand_left)],
           fill=(255, 255, 0, 255), width=int(S*0.02), joint="curve")  # Amber
    d.line([*P(*shoulder_right), *P(*elbow_right), *P(*hand_right)],
           fill=(255, 255, 0, 255), width=int(S*0.02), joint="curve")

    # Gloves (ellipses at hands)
    glove_size = 0.08
    d.ellipse([*P(hand_left[0] - glove_size/2, hand_left[1] - glove_size/2),
               *P(hand_left[0] + glove_size/2, hand_left[1] + glove_size/2)],
              fill=(0, 255, 0, 255))  # Lime
    d.ellipse([*P(hand_right[0] - glove_size/2, hand_right[1] - glove_size/2),
               *P(hand_right[0] + glove_size/2, hand_right[1] + glove_size/2)],
              fill=(0, 255, 0, 255))

    # Highlight rim
    d.ellipse([*P(head_center[0] - head_radius*1.1, head_center[1] - head_radius*1.1),
               *P(head_center[0] + head_radius*1.1, head_center[1] + head_radius*1.1)],
              outline=(255, 255, 255, 128), width=int(S*0.01))

    return img.resize((CELL, CELL), Image.LANCZOS)
