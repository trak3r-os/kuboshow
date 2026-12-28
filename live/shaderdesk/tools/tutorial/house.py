"""A drawn building: its paint, the photo a phone would take of it, and its place on screen under the projector's light."""
import io
from urllib.request import urlopen

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIZE = (1600, 1200)
QUAD = ((250, 262), (1352, 196), (1392, 986), (228, 948))   # where the projector's corners fall in the photo
LIT = (350, 330, 1350, 892)                                 # the projector's picture on the front of the building
WINDOWS = ((510, 380, 110, 180), (690, 380, 110, 180), (1080, 380, 110, 180), (510, 690, 110, 130), (1080, 690, 110, 130))
LANDING, HALL = (880, 402, 130, 130), (770, 668, 160, 214)  # a round window and an arched door


def homography(source, target):
    rows, right = [], []
    for (x, y), (u, v) in zip(source, target):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        right += [u, v]
    return np.append(np.linalg.solve(np.array(rows, float), np.array(right, float)), 1).reshape(3, 3)


def warp(image, matrix, size):
    """Draw image through matrix (image pixel to photo pixel)."""
    inverse = np.linalg.inv(matrix)
    return image.transform(size, Image.PERSPECTIVE, tuple((inverse / inverse[2, 2]).flatten()[:8]), Image.BICUBIC)


def paint():
    """The building by daylight, as reflectance: light plaster, dark glass, a door, a round window and a sign."""
    width, height = 1700, 1250
    front = Image.new("RGB", (width, height), "#0a0d14")
    draw = ImageDraw.Draw(front)
    draw.polygon([(190, 330), (850, 40), (1510, 330)], fill="#6d4a40")
    draw.rectangle((230, 326, 1470, 1010), fill="#d9cfbd")
    for y in range(340, 1010, 26):
        draw.line((230, y, 1470, y), fill="#d2c7b4", width=2)
    draw.rectangle((214, 318, 1486, 340), fill="#b3a68f")
    draw.rectangle((230, 640, 1470, 652), fill="#bfb29b")
    draw.rectangle((0, 1010, width, height), fill="#26282c")

    def window(x, y, w, h, arched=False):
        frame, glass = "#f2ede2", "#11161d"
        if arched:
            draw.pieslice((x - 9, y - 9, x + w + 9, y + w + 9), 180, 360, fill=frame)
            draw.rectangle((x - 9, y + w // 2, x + w + 9, y + h + 9), fill=frame)
            draw.pieslice((x, y, x + w, y + w), 180, 360, fill=glass)
            draw.rectangle((x, y + w // 2, x + w, y + h), fill=glass)
        else:
            draw.rectangle((x - 9, y - 9, x + w + 9, y + h + 9), fill=frame)
            draw.rectangle((x, y, x + w, y + h), fill=glass)
        draw.rectangle((x - 16, y + h + 9, x + w + 16, y + h + 20), fill="#a99c86")
    for box in WINDOWS:
        window(*box)
    window(*HALL, arched=True)
    x, y, size, _ = LANDING
    draw.ellipse((x - 9, y - 9, x + size + 9, y + size + 9), fill="#f2ede2")
    draw.ellipse((x, y, x + size, y + size), fill="#11161d")
    return front


def plane():
    """Plane pixels to photo pixels."""
    left, top, right, low = LIT
    return homography(((left, top), (right, top), (right, low), (left, low)), QUAD)


def zones():
    """The windows and doors as zones of the show."""
    left, top, right, low = LIT
    place = lambda x, y: [round((x - left) / (right - left), 4), round((y - top) / (low - top), 4)]  # noqa: E731
    return [{"name": name, "mode": "color", "color": "#ffd9a0", "points": [place(x, y), place(x + w, y), place(x + w, y + h), place(x, y + h)]}
            for name, (x, y, w, h) in [*((f"Window {n}", box) for n, box in enumerate(WINDOWS, 1)), ("Hall", HALL), ("Landing", LANDING)]]


def daylight():
    return warp(paint(), plane(), SIZE).filter(ImageFilter.GaussianBlur(.8))


def photo(url):
    """The JPEG a phone takes in the street at night, with what the desk is projecting at this moment."""
    with urlopen(url + "/preview.jpg", timeout=20) as answer:
        light = Image.open(io.BytesIO(answer.read())).convert("RGB")
    width, height = light.size
    fall = homography(((0, 0), (width, 0), (width, height), (0, height)), QUAD)
    lit = np.asarray(warp(light, fall, SIZE).filter(ImageFilter.GaussianBlur(1.4)), float) / 255
    wall = np.asarray(daylight(), float) / 255
    night = np.array((.055, .065, .09))
    seen = wall * (night + lit * .95)
    grain = np.random.default_rng(4).normal(0, .008, seen.shape[:2])[..., None]
    out = io.BytesIO()
    Image.fromarray((np.clip(seen + grain, 0, 1) ** .85 * 255).astype(np.uint8)).save(out, "JPEG", quality=90)
    return out.getvalue()


def show(studio, x, y, width, on=True):
    """Put the building on screen, lit by the desk's live picture."""
    if not on:
        studio.page.evaluate("Tut.house(0, 0, 0)")
        return
    if not getattr(studio, "house", None):
        studio.house = io.BytesIO()
        daylight().save(studio.house, "JPEG", quality=90)
        studio.page.route("**/tut-house.jpg", lambda route: route.fulfill(content_type="image/jpeg", body=studio.house.getvalue()))
    k = width / SIZE[0]
    m = homography(((0, 0), (640, 0), (640, 360), (0, 360)), [(u * k, v * k) for u, v in QUAD])
    css = "matrix3d(" + ",".join(f"{value:.8f}" for value in (
        m[0, 0], m[1, 0], 0, m[2, 0], m[0, 1], m[1, 1], 0, m[2, 1], 0, 0, 1, 0, m[0, 2], m[1, 2], 0, m[2, 2])) + ")"
    studio.page.evaluate("a => Tut.house(...a)", [x, y, width, width * SIZE[1] / SIZE[0], css, "/tut-house.jpg"])
