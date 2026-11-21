import math
from PIL import Image, ImageDraw

TITLE = "DJ with Turntables"
TAGS = ["dj", "music", "dance", "neon"]
CELL = 256
FRAMES = 16
FPS = 12

def draw(t):
    S = CELL * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * S, y * S)

    # Colors
    neon_cyan = (0, 255, 255, 255)
    neon_magenta = (255, 0, 255, 255)
    neon_amber = (255, 191, 0, 255)
    neon_lime = (50, 255, 50, 255)
    neon_white = (255, 255, 255, 255)

    # Head (ellipse)
    head_center = P(0.5, 0.4)
    head_radius = P(0.15, 0.18)
    head_bbox = [
        head_center[0] - head_radius[0],
        head_center[1] - head_radius[1],
        head_center[0] + head_radius[0],
        head_center[1] + head_radius[1]
    ]
    d.ellipse(head_bbox, fill=neon_cyan)

    # Headphones (nodding)
    nod_angle = math.sin(2 * math.pi * 2 * t) * 0.1
    d.line([
        P(0.5 - 0.15, 0.4 + 0.18),
        P(0.5 - 0.15, 0.4 + 0.18 + nod_angle),
        P(0.5 - 0.25, 0.4 + 0.18 + nod_angle)
    ], fill=neon_white, width=int(S * 0.01), joint="curve")
    d.line([
        P(0.5 + 0.15, 0.4 + 0.18),
        P(0.5 + 0.15, 0.4 + 0.18 + nod_angle),
        P(0.5 + 0.25, 0.4 + 0.18 + nod_angle)
    ], fill=neon_white, width=int(S * 0.01), joint="curve")

    # Torso (polygon)
    torso_points = [
        P(0.5, 0.4 + 0.18),
        P(0.45, 0.6),
        P(0.55, 0.6),
        P(0.5, 0.4 + 0.18)
    ]
    d.polygon(torso_points, fill=neon_magenta)

    # Arms (pumping)
    pump_angle = math.sin(2 * math.pi * 2 * t) * 0.2
    # Left arm (scratching)
    d.line([
        P(0.5, 0.5),
        P(0.4, 0.5 + pump_angle),
        P(0.3, 0.5 + pump_angle * 0.5)
    ], fill=neon_lime, width=int(S * 0.015), joint="curve")
    # Right arm (pumping)
    d.line([
        P(0.5, 0.5),
        P(0.6, 0.5 + pump_angle),
        P(0.7, 0.5 + pump_angle * 0.5)
    ], fill=neon_amber, width=int(S * 0.015), joint="curve")

    # Turntables (rotating)
    turntable_radius = P(0.12, 0.12)
    # Left turntable
    left_tt_center = P(0.25, 0.75)
    left_tt_bbox = [
        left_tt_center[0] - turntable_radius[0],
        left_tt_center[1] - turntable_radius[1],
        left_tt_center[0] + turntable_radius[0],
        left_tt_center[1] + turntable_radius[1]
    ]
    d.ellipse(left_tt_bbox, fill=neon_white)
    # Right turntable
    right_tt_center = P(0.75, 0.75)
    right_tt_bbox = [
        right_tt_center[0] - turntable_radius[0],
        right_tt_center[1] - turntable_radius[1],
        right_tt_center[0] + turntable_radius[0],
        right_tt_center[1] + turntable_radius[1]
    ]
    d.ellipse(right_tt_bbox, fill=neon_white)

    # Vinyl records (rotating)
    record_radius = P(0.08, 0.08)
    # Left record
    left_record_center = P(0.25, 0.75)
    left_record_bbox = [
        left_record_center[0] - record_radius[0],
        left_record_center[1] - record_radius[1],
        left_record_center[0] + record_radius[0],
        left_record_center[1] + record_radius[1]
    ]
    d.ellipse(left_record_bbox, fill=neon_amber)
    # Right record
    right_record_center = P(0.75, 0.75)
    right_record_bbox = [
        right_record_center[0] - record_radius[0],
        right_record_center[1] - record_radius[1],
        right_record_center[0] + record_radius[0],
        right_record_center[1] + record_radius[1]
    ]
    d.ellipse(right_record_bbox, fill=neon_cyan)

    # Record rotation (spinning)
    record_angle = 2 * math.pi * 4 * t
    # Left record needle
    needle_x = left_record_center[0] + math.cos(record_angle) * record_radius[0] * 0.8
    needle_y = left_record_center[1] + math.sin(record_angle) * record_radius[1] * 0.8
    d.line([
        P(0.25, 0.75),
        (needle_x, needle_y)
    ], fill=neon_white, width=int(S * 0.008), joint="curve")

    # Right record rotation (spinning)
    right_record_angle = 2 * math.pi * 3 * t
    right_needle_x = right_record_center[0] + math.cos(right_record_angle) * record_radius[0] * 0.8
    right_needle_y = right_record_center[1] + math.sin(right_record_angle) * record_radius[1] * 0.8
    d.line([
        P(0.75, 0.75),
        (right_needle_x, right_needle_y)
    ], fill=neon_white, width=int(S * 0.008), joint="curve")

    return img.resize((CELL, CELL), Image.LANCZOS)
