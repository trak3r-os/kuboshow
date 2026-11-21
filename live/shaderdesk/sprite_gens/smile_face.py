import math
import random
from PIL import Image, ImageDraw

TITLE = "Winking Face"
TAGS = ["face", "emoji", "neon", "animated"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Bobbing motion
    bob = 0.05 * math.sin(2 * math.pi * 2 * t)

    # Face (round)
    face_y = 0.5 + bob
    face_r = 0.35
    d.ellipse([*P(0.5 - face_r, face_y - face_r), *P(0.5 + face_r, face_y + face_r)], fill=(0, 255, 255, 255))

    # Eyes (winking)
    eye_r = 0.05
    wink = 0.5 * (1 + math.sin(2 * math.pi * 4 * t))  # Wink every 2 cycles
    left_eye_y = face_y - 0.1
    right_eye_y = face_y - 0.1 + 0.05 * wink  # Right eye winks

    # Left eye (open)
    d.ellipse([*P(0.5 - 0.15 - eye_r, left_eye_y - eye_r), *P(0.5 - 0.15 + eye_r, left_eye_y + eye_r)], fill=(255, 255, 255, 255))

    # Right eye (winking)
    d.line([*P(0.5 + 0.15 - eye_r, right_eye_y), *P(0.5 + 0.15 + eye_r, right_eye_y)], fill=(255, 255, 255, 255), width=int(0.02 * S), joint="curve")

    # Eyebrows (moving)
    brow_offset = 0.03 * math.sin(2 * math.pi * 3 * t)
    d.line([*P(0.5 - 0.15 - 0.08, left_eye_y - 0.08 + brow_offset), *P(0.5 - 0.15 + 0.08, left_eye_y - 0.08 + brow_offset)], fill=(255, 255, 0, 255), width=int(0.02 * S), joint="curve")
    d.line([*P(0.5 + 0.15 - 0.08, right_eye_y - 0.08 + brow_offset), *P(0.5 + 0.15 + 0.08, right_eye_y - 0.08 + brow_offset)], fill=(255, 255, 0, 255), width=int(0.02 * S), joint="curve")

    # Smile (wide)
    smile_height = 0.15 + 0.05 * math.sin(2 * math.pi * 2 * t)
    d.arc([*P(0.5 - 0.2, face_y + 0.05), *P(0.5 + 0.2, face_y + 0.05 + smile_height)], start=0, end=180, fill=(255, 0, 255, 255), width=int(0.03 * S))

    # Rim highlight
    d.ellipse([*P(0.5 - face_r * 0.9, face_y - face_r * 0.9), *P(0.5 + face_r * 0.9, face_y + face_r * 0.9)], outline=(255, 255, 255, 128), width=int(0.02 * S))

    return img.resize((CELL, CELL), Image.LANCZOS)
