"""Makes the small pictures of the guests' voting cards in web/thumbs/, from the title cards of Amiga Arcade and from
two screenshots of our own programs (made once on the PC; they are kept in web/thumbs/).

    python3 thumbs.py [--wall shot.png] [--drag shot.png]
"""
import argparse
import re
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ARCADE = HERE.parent / "amiga-arcade"
SIZE = (320, 200)
sys.dont_write_bytecode = True
sys.path.insert(0, str(ARCADE))


def slug(name):
    return re.sub("[^a-z0-9]", "", name.lower())


def save(im, name):
    im.convert("RGB").resize(SIZE, Image.LANCZOS).save(HERE / "web" / "thumbs" / (slug(name) + ".jpg"), quality=82)


def card(path):
    """The opening title (top 1024 x 640 of the arcade's picture) on a night sky."""
    a = Image.open(path).convert("RGBA").crop((0, 0, 1024, 640))
    a = a.crop(a.getchannel("A").point(lambda v: 255 if v > 80 else 0).getbbox())
    back = Image.new("RGBA", (640, 400))
    for y in range(400):
        t = y / 399
        back.paste((int(8 + 34 * t), int(9 + 4 * t), int(36 + 50 * t), 255), (0, y, 640, y + 1))
    k = min(600 / a.width, 370 / a.height)
    a = a.resize((int(a.width * k), int(a.height * k)), Image.LANCZOS)
    back.alpha_composite(a, ((640 - a.width) // 2, (400 - a.height) // 2))
    return back


def shot(path, top=20, bottom=700):
    """The Amiga's picture out of an emulator screenshot (1280 x 720)."""
    return Image.open(path).crop((213, top, 1067, bottom))


if __name__ == "__main__":
    from programs import PROGRAMS

    ap = argparse.ArgumentParser()
    ap.add_argument("--wall")
    ap.add_argument("--drag")
    args = ap.parse_args()
    (HERE / "web" / "thumbs").mkdir(parents=True, exist_ok=True)
    for p in PROGRAMS:
        save(card(ARCADE / "pictures" / ("aa_t_%s.png" % p["key"])), p["name"])
    if args.wall:
        save(shot(args.wall, 80, 614), "Amiga Wall")      # without the small line at the top
    if args.drag:
        save(shot(args.drag), "Amiga Drag")
    print(sorted(f.name for f in (HERE / "web" / "thumbs").iterdir()))
