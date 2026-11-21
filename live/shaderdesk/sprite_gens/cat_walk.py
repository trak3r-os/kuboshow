import math
import random
from PIL import Image, ImageDraw

TITLE = "Walking Cat"
TAGS = ["animal", "walk", "neon"]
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
    body_height = 0.6
    body_width = 0.4
    head_radius = 0.12
    ear_size = 0.06
    tail_length = 0.3

    # Walk cycle parameters
    step_height = 0.1
    step_width = 0.2
    step_phase = math.pi * 2 * t

    # Body position (bobbing)
    body_y = 0.5 + step_height * math.sin(step_phase)
    body_x = 0.5 + step_width * math.sin(step_phase)

    # Head position
    head_x = body_x + 0.15 * math.cos(step_phase)
    head_y = body_y - 0.25

    # Tail curl
    tail_curl = 0.15 * math.sin(math.pi * 2 * t * 2)
    tail_tip_x = body_x - 0.2
    tail_tip_y = body_y + 0.1 + tail_curl

    # Limb angles (walk cycle)
    front_leg_angle = math.pi/4 + 0.3 * math.sin(step_phase)
    back_leg_angle = math.pi/4 - 0.3 * math.sin(step_phase)

    # Draw tail
    d.line([*P(body_x - 0.1, body_y + 0.1),
            *P(tail_tip_x, tail_tip_y)],
           fill=LIME, width=int(S * 0.02), joint="curve")

    # Draw body
    body_points = [
        P(body_x - body_width/2, body_y - body_height/2),
        P(body_x + body_width/2, body_y - body_height/2),
        P(body_x + body_width/2, body_y + body_height/2),
        P(body_x - body_width/2, body_y + body_height/2)
    ]
    d.polygon(body_points, fill=CYAN)

    # Draw head
    d.ellipse([*P(head_x - head_radius, head_y - head_radius),
               *P(head_x + head_radius, head_y + head_radius)], fill=MAGENTA)

    # Draw ears
    ear_offset = head_radius * 0.8
    d.ellipse([*P(head_x - ear_offset - ear_size, head_y - ear_offset - ear_size),
               *P(head_x - ear_offset + ear_size, head_y - ear_offset + ear_size)], fill=AMBER)
    d.ellipse([*P(head_x + ear_offset - ear_size, head_y - ear_offset - ear_size),
               *P(head_x + ear_offset + ear_size, head_y - ear_offset + ear_size)], fill=AMBER)

    # Draw front legs
    leg_length = 0.3
    leg_thickness = 0.03
    upper_leg_length = 0.15

    # Front left leg
    front_leg_x = body_x - 0.1
    front_leg_y = body_y + 0.1
    elbow_x = front_leg_x + upper_leg_length * math.cos(front_leg_angle)
    elbow_y = front_leg_y + upper_leg_length * math.sin(front_leg_angle)
    d.line([*P(front_leg_x, front_leg_y),
            *P(elbow_x, elbow_y),
            *P(elbow_x + (leg_length - upper_leg_length) * math.cos(front_leg_angle),
               elbow_y + (leg_length - upper_leg_length) * math.sin(front_leg_angle))],
           fill=WHITE, width=int(S * leg_thickness), joint="curve")

    # Front right leg
    front_leg_x = body_x + 0.1
    front_leg_y = body_y + 0.1
    elbow_x = front_leg_x + upper_leg_length * math.cos(front_leg_angle)
    elbow_y = front_leg_y + upper_leg_length * math.sin(front_leg_angle)
    d.line([*P(front_leg_x, front_leg_y),
            *P(elbow_x, elbow_y),
            *P(elbow_x + (leg_length - upper_leg_length) * math.cos(front_leg_angle),
               elbow_y + (leg_length - upper_leg_length) * math.sin(front_leg_angle))],
           fill=WHITE, width=int(S * leg_thickness), joint="curve")

    # Draw back legs
    # Back left leg
    back_leg_x = body_x - 0.1
    back_leg_y = body_y - 0.1
    elbow_x = back_leg_x + upper_leg_length * math.cos(back_leg_angle)
    elbow_y = back_leg_y + upper_leg_length * math.sin(back_leg_angle)
    d.line([*P(back_leg_x, back_leg_y),
            *P(elbow_x, elbow_y),
            *P(elbow_x + (leg_length - upper_leg_length) * math.cos(back_leg_angle),
               elbow_y + (leg_length - upper_leg_length) * math.sin(back_leg_angle))],
           fill=WHITE, width=int(S * leg_thickness), joint="curve")

    # Back right leg
    back_leg_x = body_x + 0.1
    back_leg_y = body_y - 0.1
    elbow_x = back_leg_x + upper_leg_length * math.cos(back_leg_angle)
    elbow_y = back_leg_y + upper_leg_length * math.sin(back_leg_angle)
    d.line([*P(back_leg_x, back_leg_y),
            *P(elbow_x, elbow_y),
            *P(elbow_x + (leg_length - upper_leg_length) * math.cos(back_leg_angle),
               elbow_y + (leg_length - upper_leg_length) * math.sin(back_leg_angle))],
           fill=WHITE, width=int(S * leg_thickness), joint="curve")

    return img.resize((CELL, CELL), Image.LANCZOS)
