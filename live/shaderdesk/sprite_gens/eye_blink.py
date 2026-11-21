import math
import random
from PIL import Image, ImageDraw, ImageFilter

TITLE = "Stylized Eye"
TAGS = ["eye", "neon", "vector", "mask"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Eye parameters
    eye_center_x = 0.5
    eye_center_y = 0.5
    eye_radius = 0.35

    # Blinking animation (once per loop)
    blink = math.sin(math.pi * 2 * t)  # -1 to 1
    blink_amount = max(0, 1.0 - (blink * 0.5 + 0.5) * 0.8)  # 0 to 1

    # Looking left/right animation
    look = math.sin(math.pi * 2 * t * 2)  # -1 to 1
    look_offset = look * 0.15

    # Draw eye white
    d.ellipse([
        *P(eye_center_x - eye_radius, eye_center_y - eye_radius * blink_amount),
        *P(eye_center_x + eye_radius, eye_center_y + eye_radius * blink_amount)
    ], fill=(255, 255, 255, 255))

    # Draw iris
    iris_radius = eye_radius * 0.7
    iris_x = eye_center_x + look_offset
    iris_y = eye_center_y
    d.ellipse([
        *P(iris_x - iris_radius, iris_y - iris_radius * blink_amount),
        *P(iris_x + iris_radius, iris_y + iris_radius * blink_amount)
    ], fill=(0, 255, 255, 255))  # Cyan iris

    # Draw pupil
    pupil_radius = iris_radius * 0.5
    pupil_x = iris_x + look_offset * 0.5
    pupil_y = iris_y
    d.ellipse([
        *P(pupil_x - pupil_radius, pupil_y - pupil_radius * blink_amount),
        *P(pupil_x + pupil_radius, pupil_y + pupil_radius * blink_amount)
    ], fill=(0, 0, 0, 255))  # Black pupil

    # Add highlight
    highlight_radius = pupil_radius * 0.3
    highlight_x = pupil_x - pupil_radius * 0.4
    highlight_y = pupil_y - pupil_radius * 0.4 * blink_amount
    d.ellipse([
        *P(highlight_x - highlight_radius, highlight_y - highlight_radius),
        *P(highlight_x + highlight_radius, highlight_y + highlight_radius)
    ], fill=(255, 255, 255, 128))  # White highlight

    # Add outer glow
    glow_radius = eye_radius * 1.1
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    glow_d = ImageDraw.Draw(glow)
    glow_d.ellipse([
        *P(eye_center_x - glow_radius, eye_center_y - glow_radius * blink_amount),
        *P(eye_center_x + glow_radius, eye_center_y + glow_radius * blink_amount)
    ], fill=(0, 255, 255, 32))  # Cyan glow
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(radius=S*0.02)))

    return img.resize((CELL, CELL), Image.LANCZOS)
