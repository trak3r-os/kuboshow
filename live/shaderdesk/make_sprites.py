"""Build animated alpha sprite sheets (assets/sprites/<id>.png + <id>.json) from generator scripts.

Each generator is a module in sprite_gens/<id>.py that defines:

    TITLE  = "DJ at the decks"        # human-readable name
    TAGS   = ["people", "dj"]         # free-form tags
    CELL   = 256                      # frame size in pixels (square), 64..512
    FRAMES = 16                       # frames in the loop, 4..64
    FPS    = 12                       # playback rate of the loop
    def draw(t): ...                  # t in [0, 1); returns a PIL RGBA image CELL x CELL
                                      # draw(0) and draw(1) must be the same picture (seamless loop)

The sheet is a grid of cols x rows cells, row-major, top-left first (the sidecar JSON records the
grid). A sheet is at most 2048 px per side. Frames are validated before anything is written.

Usage: python3 make_sprites.py [--only ID ...] [--out DIR] [--check]
"""
import argparse
import importlib
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DEFAULT = os.path.join(HERE, "assets", "sprites")
MAX_SHEET = 2048
MIN_COVER, MAX_COVER = 0.01, 0.90   # fraction of non-transparent pixels in a frame
MIN_MOTION = 0.0005                 # mean abs RGBA diff between consecutive frames (0..1)
LOOP_RATIO = 2.5                    # last->first step may be at most this many times the mean step


class SpriteError(Exception):
    pass


def grid_for(frames):
    cols = int(math.ceil(math.sqrt(frames)))
    return cols, int(math.ceil(frames / float(cols)))


def validate_meta(mod):
    for k in ("TITLE", "TAGS", "CELL", "FRAMES", "FPS", "draw"):
        if not hasattr(mod, k):
            raise SpriteError("missing %s" % k)
    if not isinstance(mod.TITLE, str) or not mod.TITLE.strip():
        raise SpriteError("TITLE must be a non-empty string")
    if not isinstance(mod.TAGS, (list, tuple)) or not all(isinstance(t, str) for t in mod.TAGS):
        raise SpriteError("TAGS must be a list of strings")
    if not isinstance(mod.CELL, int) or not 64 <= mod.CELL <= 512:
        raise SpriteError("CELL must be an int in 64..512")
    if not isinstance(mod.FRAMES, int) or not 4 <= mod.FRAMES <= 64:
        raise SpriteError("FRAMES must be an int in 4..64")
    if not isinstance(mod.FPS, (int, float)) or not 1 <= mod.FPS <= 60:
        raise SpriteError("FPS must be in 1..60")
    cols, rows = grid_for(mod.FRAMES)
    if cols * mod.CELL > MAX_SHEET or rows * mod.CELL > MAX_SHEET:
        raise SpriteError("sheet %dx%d exceeds %d px" % (cols * mod.CELL, rows * mod.CELL, MAX_SHEET))


def render_frames(mod):
    frames = []
    for i in range(mod.FRAMES):
        img = mod.draw(i / float(mod.FRAMES))
        if not isinstance(img, Image.Image):
            raise SpriteError("draw() must return a PIL image (frame %d)" % i)
        img = img.convert("RGBA")
        if img.size != (mod.CELL, mod.CELL):
            raise SpriteError("frame %d is %s, expected %dx%d" % (i, img.size, mod.CELL, mod.CELL))
        frames.append(np.asarray(img, dtype=np.float32) / 255.0)
    return frames


def _premul(a):
    return np.concatenate([a[..., :3] * a[..., 3:4], a[..., 3:4]], axis=-1)


def validate_frames(frames, frames_n):
    """Returns a dict of measurements; raises SpriteError on a bad loop."""
    cover = [float((f[..., 3] > 0.02).mean()) for f in frames]
    if min(cover) < MIN_COVER:
        raise SpriteError("a frame is (almost) empty: coverage %.3f" % min(cover))
    if max(cover) > MAX_COVER:
        raise SpriteError("a frame fills the whole cell: coverage %.3f (a cutout must leave room)" % max(cover))
    pm = [_premul(f) for f in frames]
    steps = [float(np.abs(pm[(i + 1) % frames_n] - pm[i]).mean()) for i in range(frames_n)]
    inner = steps[:-1]
    mean_step = sum(inner) / len(inner)
    if mean_step < MIN_MOTION:
        raise SpriteError("no visible motion (mean step %.5f)" % mean_step)
    if steps[-1] > LOOP_RATIO * max(inner):
        raise SpriteError("loop seam: last->first step %.4f vs max inner step %.4f" % (steps[-1], max(inner)))
    return {"coverage_min": round(min(cover), 3), "coverage_max": round(max(cover), 3),
            "motion": round(mean_step, 4), "seam": round(steps[-1], 4)}


def build_sheet(mod, frames):
    cols, rows = grid_for(mod.FRAMES)
    sheet = np.zeros((rows * mod.CELL, cols * mod.CELL, 4), dtype=np.uint8)
    for i, f in enumerate(frames):
        r, c = divmod(i, cols)
        sheet[r * mod.CELL:(r + 1) * mod.CELL, c * mod.CELL:(c + 1) * mod.CELL] = np.round(f * 255).astype(np.uint8)
    return Image.fromarray(sheet, "RGBA"), cols, rows


def build(gen_id, out_dir, write=True):
    sys.path.insert(0, HERE)
    mod = importlib.import_module("sprite_gens." + gen_id)
    validate_meta(mod)
    frames = render_frames(mod)
    stats = validate_frames(frames, mod.FRAMES)
    sheet, cols, rows = build_sheet(mod, frames)
    meta = {"title": mod.TITLE, "tags": list(mod.TAGS), "cols": cols, "rows": rows, "frames": mod.FRAMES,
            "fps": float(mod.FPS), "cell": mod.CELL}
    if write:
        os.makedirs(out_dir, exist_ok=True)
        sheet.save(os.path.join(out_dir, gen_id + ".png"), optimize=True)
        with open(os.path.join(out_dir, gen_id + ".json"), "w") as fh:
            json.dump(meta, fh, indent=1, sort_keys=True)
            fh.write("\n")
    return meta, stats


def generator_ids():
    d = os.path.join(HERE, "sprite_gens")
    return sorted(f[:-3] for f in os.listdir(d) if f.endswith(".py") and not f.startswith("_"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", help="generator ids (default: all)")
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    args = ap.parse_args(argv)
    bad = 0
    for gid in args.only or generator_ids():
        try:
            meta, stats = build(gid, args.out, write=not args.check)
            print("ok   %-22s %2d frames %dx%d  %s" % (gid, meta["frames"], meta["cols"] * meta["cell"],
                                                       meta["rows"] * meta["cell"], stats))
        except Exception as e:  # noqa: BLE001 - report every generator, keep going
            bad += 1
            print("FAIL %-22s %s: %s" % (gid, type(e).__name__, e))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
