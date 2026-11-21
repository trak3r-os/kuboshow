import math
import random
from PIL import Image, ImageDraw, ImageFilter, ImageChops

TITLE = "Pulsing Heart"
TAGS = ["heart", "pulse", "neon", "loop"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Heart pulse (scale)
    pulse = 0.9 + 0.1 * math.sin(2 * math.pi * 2 * t)  # 2 full pulses per loop

    # Heart shape (simplified)
    cx, cy = 0.5, 0.5
    r = 0.25 * pulse

    # Draw heart (two circles and a triangle)
    d.ellipse([*P(cx - r, cy - r), *P(cx, cy + r)], fill=(255, 0, 128, 200))  # Left lobe
    d.ellipse([*P(cx, cy - r), *P(cx + r, cy + r)], fill=(255, 0, 128, 200))  # Right lobe
    d.polygon([P(cx - r, cy), P(cx, cy - r * 1.5), P(cx + r, cy)], fill=(255, 0, 128, 200))  # Top

    # Outer glow ring (expands and fades)
    glow_size = 0.3 + 0.1 * math.sin(2 * math.pi * 2 * t)  # Same pulse timing
    glow_alpha = int(128 + 64 * math.sin(2 * math.pi * 2 * t))  # Convert to integer
    glow_width = int(S * 0.02)  # Convert to integer
    d.ellipse([*P(cx - glow_size, cy - glow_size), *P(cx + glow_size, cy + glow_size)],
              outline=(255, 0, 128, glow_alpha), width=glow_width)

    # Add a subtle highlight
    highlight_size = 0.15 * pulse
    d.ellipse([*P(cx - highlight_size, cy - highlight_size * 0.7),
               *P(cx + highlight_size, cy + highlight_size * 0.3)],
              fill=(255, 255, 255, 128))

    return img.resize((CELL, CELL), Image.LANCZOS)
