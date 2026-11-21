import math
import random
from PIL import Image, ImageDraw

TITLE = "Singer with Microphone"
TAGS = ["music", "performance", "dance"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)
    rng = random.Random(7)

    # Periodic motion parameters
    head_tilt = math.sin(2 * math.pi * 2 * t) * 0.15
    arm_sweep = math.sin(2 * math.pi * 3 * t) * 0.3
    mic_bounce = math.sin(2 * math.pi * 4 * t) * 0.05
    note_float = math.sin(2 * math.pi * 1 * t) * 0.1

    # Body (torso)
    torso = [
        P(0.4, 0.6),
        P(0.6, 0.6),
        P(0.55, 0.8),
        P(0.45, 0.8)
    ]
    d.polygon(torso, fill=(255, 20, 147, 200))  # Magenta

    # Head
    head_center = (0.5, 0.4)
    head_radius = 0.1
    d.ellipse([
        *P(head_center[0] - head_radius, head_center[1] - head_radius),
        *P(head_center[0] + head_radius, head_center[1] + head_radius)
    ], fill=(0, 255, 255, 220))  # Cyan

    # Head tilt (rotate head)
    tilt_angle = head_tilt * math.pi / 4
    d.line([
        *P(head_center[0], head_center[1] - head_radius),
        *P(head_center[0] + math.sin(tilt_angle) * head_radius,
           head_center[1] - math.cos(tilt_angle) * head_radius)
    ], fill=(255, 255, 255, 255), width=int(S * 0.01), joint="curve")

    # Left arm (holding mic)
    shoulder_left = (0.45, 0.6)
    elbow_left = (0.45, 0.5)
    hand_left = (0.45, 0.4)
    d.line([
        *P(*shoulder_left),
        *P(*elbow_left),
        *P(*hand_left)
    ], fill=(255, 255, 0, 220), width=int(S * 0.015), joint="curve")

    # Right arm (sweeping)
    shoulder_right = (0.55, 0.6)
    elbow_right = (0.55 + arm_sweep, 0.5)
    hand_right = (0.55 + arm_sweep * 1.5, 0.4)
    d.line([
        *P(*shoulder_right),
        *P(*elbow_right),
        *P(*hand_right)
    ], fill=(0, 255, 0, 220), width=int(S * 0.015), joint="curve")

    # Microphone stand and mic
    mic_stand = [
        P(0.45, 0.4),
        P(0.45, 0.3),
        P(0.47, 0.3)
    ]
    d.polygon(mic_stand, fill=(255, 165, 0, 200))  # Amber

    mic = [
        P(0.45, 0.3 + mic_bounce),
        P(0.47, 0.3 + mic_bounce),
        P(0.46, 0.25 + mic_bounce)
    ]
    d.polygon(mic, fill=(255, 255, 255, 220))  # White

    # Floating music notes
    for i in range(3):
        note_x = 0.5 + (i - 1) * 0.1
        note_y = 0.2 + note_float * (i + 1)
        d.ellipse([
            *P(note_x - 0.02, note_y - 0.02),
            *P(note_x + 0.02, note_y + 0.02)
        ], fill=(255, 255, 0, 180))  # Yellow
        d.line([
            *P(note_x, note_y + 0.02),
            *P(note_x, note_y + 0.08)
        ], fill=(255, 255, 255, 200), width=int(S * 0.008))

    return img.resize((CELL, CELL), Image.LANCZOS)
