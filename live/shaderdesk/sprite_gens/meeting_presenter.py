import math
import random
from PIL import Image, ImageDraw

TITLE = "Presenter with Chart"
TAGS = ["person", "business", "chart", "animation"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Colors
    cyan = (0, 255, 255, 255)
    magenta = (255, 0, 255, 255)
    amber = (255, 191, 0, 255)
    lime = (128, 255, 0, 255)
    white = (255, 255, 255, 255)

    # Body parameters
    body_width = 0.15
    body_height = 0.35
    body_x = 0.5
    body_y = 0.65

    # Head
    head_radius = 0.08
    head_x = body_x
    head_y = body_y - body_height/2 - head_radius
    d.ellipse([*P(head_x - head_radius, head_y - head_radius),
               *P(head_x + head_radius, head_y + head_radius)], fill=cyan)

    # Torso
    torso_points = [
        P(body_x - body_width/2, body_y - body_height/2),
        P(body_x + body_width/2, body_y - body_height/2),
        P(body_x + body_width/2, body_y + body_height/2),
        P(body_x - body_width/2, body_y + body_height/2)
    ]
    d.polygon(torso_points, fill=magenta)

    # Arms
    arm_length = 0.25
    upper_arm_angle = math.pi/4 + math.sin(2*math.pi*t) * 0.3
    lower_arm_angle = math.pi/2 + math.sin(4*math.pi*t) * 0.5

    # Right arm (pointing)
    shoulder_right = P(body_x + body_width/2, body_y - body_height/4)
    elbow_right_x = shoulder_right[0] + math.cos(upper_arm_angle) * arm_length * S / 2
    elbow_right_y = shoulder_right[1] + math.sin(upper_arm_angle) * arm_length * S / 2
    hand_right_x = elbow_right_x + math.cos(upper_arm_angle + lower_arm_angle) * arm_length * S / 2
    hand_right_y = elbow_right_y + math.sin(upper_arm_angle + lower_arm_angle) * arm_length * S / 2

    d.line([shoulder_right, (elbow_right_x, elbow_right_y)], fill=lime, width=int(S*0.02), joint="curve")
    d.line([(elbow_right_x, elbow_right_y), (hand_right_x, hand_right_y)], fill=lime, width=int(S*0.02), joint="curve")

    # Left arm (swinging)
    shoulder_left = P(body_x - body_width/2, body_y - body_height/4)
    arm_swing = math.sin(2*math.pi*t) * 0.4
    elbow_left_x = shoulder_left[0] + math.cos(math.pi/2 + arm_swing) * arm_length * S / 2
    elbow_left_y = shoulder_left[1] + math.sin(math.pi/2 + arm_swing) * arm_length * S / 2
    hand_left_x = elbow_left_x + math.cos(math.pi/2 + arm_swing + math.pi/4) * arm_length * S / 2
    hand_left_y = elbow_left_y + math.sin(math.pi/2 + arm_swing + math.pi/4) * arm_length * S / 2

    d.line([shoulder_left, (elbow_left_x, elbow_left_y)], fill=amber, width=int(S*0.02), joint="curve")
    d.line([(elbow_left_x, elbow_left_y), (hand_left_x, hand_left_y)], fill=amber, width=int(S*0.02), joint="curve")

    # Legs
    leg_length = 0.3
    leg_width = 0.05
    d.rectangle([*P(body_x - leg_width/2, body_y + body_height/2),
                 *P(body_x + leg_width/2, body_y + body_height/2 + leg_length)], fill=white)

    # Chart
    chart_width = 0.3
    chart_height = 0.25
    chart_x = body_x + body_width/2 + 0.1
    chart_y = body_y - body_height/4

    # Chart bars
    bar_width = chart_width / 4
    bar_spacing = bar_width * 0.2
    bar_height = chart_height * 0.8 * (0.5 + 0.5 * math.sin(3*math.pi*t))

    for i in range(4):
        bar_x = chart_x - chart_width/2 + i * (bar_width + bar_spacing)
        bar_y = chart_y + chart_height/2
        bar_color = [cyan, magenta, amber, lime][i]
        d.rectangle([*P(bar_x, bar_y - bar_height),
                     *P(bar_x + bar_width, bar_y)], fill=bar_color)

    # Chart base
    d.rectangle([*P(chart_x - chart_width/2, chart_y + chart_height/2),
                 *P(chart_x + chart_width/2, chart_y + chart_height/2 + 0.01)], fill=white)

    return img.resize((CELL, CELL), Image.LANCZOS)
