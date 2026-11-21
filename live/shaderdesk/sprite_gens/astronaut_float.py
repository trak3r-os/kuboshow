import math
import random
from PIL import Image, ImageDraw

TITLE = "Floating Astronaut"
TAGS = ["space", "astronaut", "neon", "silhouette"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rnd = random.Random(7)

    # Helmet (round with tumbling effect)
    helmet_radius = 0.25
    helmet_center = (0.5, 0.5)
    tumble_angle = math.sin(2 * math.pi * t) * 0.15
    helmet_points = []
    for i in range(12):
        angle = 2 * math.pi * i / 12 + tumble_angle
        x = helmet_center[0] + helmet_radius * math.cos(angle)
        y = helmet_center[1] + helmet_radius * math.sin(angle)
        helmet_points.append(P(x, y))

    # Body (torso polygon)
    body_width = 0.15
    body_height = 0.3
    body_y = helmet_center[1] + helmet_radius
    body_points = [
        P(helmet_center[0] - body_width, body_y),
        P(helmet_center[0] + body_width, body_y),
        P(helmet_center[0] + body_width * 0.8, body_y + body_height),
        P(helmet_center[0] - body_width * 0.8, body_y + body_height)
    ]

    # Limbs (forward kinematics)
    limb_length = 0.2
    limb_thickness = 0.03
    limb_bend = math.sin(2 * math.pi * t) * 0.2

    # Left arm
    left_shoulder = (helmet_center[0] - body_width * 0.8, body_y + body_height * 0.2)
    left_elbow = (
        left_shoulder[0] - limb_length * math.cos(limb_bend),
        left_shoulder[1] + limb_length * math.sin(limb_bend)
    )
    left_hand = (
        left_elbow[0] - limb_length * math.cos(limb_bend * 0.5),
        left_elbow[1] + limb_length * math.sin(limb_bend * 0.5)
    )

    # Right arm
    right_shoulder = (helmet_center[0] + body_width * 0.8, body_y + body_height * 0.2)
    right_elbow = (
        right_shoulder[0] + limb_length * math.cos(limb_bend),
        right_shoulder[1] + limb_length * math.sin(limb_bend)
    )
    right_hand = (
        right_elbow[0] + limb_length * math.cos(limb_bend * 0.5),
        right_elbow[1] + limb_length * math.sin(limb_bend * 0.5)
    )

    # Left leg
    left_hip = (helmet_center[0] - body_width * 0.4, body_y + body_height)
    left_knee = (
        left_hip[0] - limb_length * 0.3 * math.cos(limb_bend * 0.7),
        left_hip[1] + limb_length * 0.3 * math.sin(limb_bend * 0.7)
    )
    left_foot = (
        left_knee[0] - limb_length * 0.3 * math.cos(limb_bend * 0.3),
        left_knee[1] + limb_length * 0.3 * math.sin(limb_bend * 0.3)
    )

    # Right leg
    right_hip = (helmet_center[0] + body_width * 0.4, body_y + body_height)
    right_knee = (
        right_hip[0] + limb_length * 0.3 * math.cos(limb_bend * 0.7),
        right_hip[1] + limb_length * 0.3 * math.sin(limb_bend * 0.7)
    )
    right_foot = (
        right_knee[0] + limb_length * 0.3 * math.cos(limb_bend * 0.3),
        right_knee[1] + limb_length * 0.3 * math.sin(limb_bend * 0.3)
    )

    # Draw astronaut (neon colors)
    d.polygon(helmet_points, fill=(0, 255, 255, 200))  # Cyan helmet
    d.polygon(body_points, fill=(255, 0, 255, 200))     # Magenta body

    # Draw limbs
    d.line([P(*left_shoulder), P(*left_elbow), P(*left_hand)], fill=(255, 255, 0, 200), width=int(S * 0.02), joint="curve")  # Yellow left arm
    d.line([P(*right_shoulder), P(*right_elbow), P(*right_hand)], fill=(0, 255, 0, 200), width=int(S * 0.02), joint="curve")  # Lime right arm
    d.line([P(*left_hip), P(*left_knee), P(*left_foot)], fill=(255, 165, 0, 200), width=int(S * 0.02), joint="curve")  # Amber left leg
    d.line([P(*right_hip), P(*right_knee), P(*right_foot)], fill=(255, 255, 255, 200), width=int(S * 0.02), joint="curve")  # White right leg

    # Add twinkling stars
    for _ in range(8):
        x = rnd.random()
        y = rnd.random()
        size = rnd.uniform(0.01, 0.03)
        d.ellipse([P(x - size, y - size), P(x + size, y + size)], fill=(255, 255, 255, int(150 * (0.5 + 0.5 * math.sin(4 * math.pi * t)))))

    return img.resize((CELL, CELL), Image.LANCZOS)
