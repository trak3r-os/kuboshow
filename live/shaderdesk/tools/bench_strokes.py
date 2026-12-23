#!/usr/bin/env python3
"""Measures the cost per frame of outlines and frames, offscreen (render + glFinish).

Without numpy: works on the Raspberry Pi. Budget at 25 fps: 40 ms per frame.
Columns: band = how strokes are drawn; box = the same program over the whole bounding box; full = the output
pass program over the box, which is how outline zones were drawn before (and still are under a trail effect).
Usage: python tools/bench_strokes.py [--mode 800x600] [--n 30]
"""
import argparse
import math
import statistics
import time
from pathlib import Path

from glreal import GL
import output_gl
from mesa import dimensions, pbuffer
from renderer import Renderer
from show import Store
from zone_outline import NEON_OUTLINE

PATHS = ("band", "box", "full")


def rect(left, top, right, bottom):
    return [[left, top], [right, top], [right, bottom], [left, bottom]]


def outline(points, color="#00dfff", **style):
    return {"mode": "outline", "color": color, "points": points, "outline": style or NEON_OUTLINE}


HEXAGON = [[.5 + .44 * math.cos(i * math.tau / 6), .5 + .44 * math.sin(i * math.tau / 6)] for i in range(6)]
COLOUR = {"mode": "color", "color": "#203060", "points": rect(.08, .08, .92, .92)}
CASES = (
    ("no zones", []),
    ("1 colour zone", [COLOUR]),
    ("1 large solid outline", [outline(rect(.08, .08, .92, .92), style="solid", width=4)]),
    ("2 large neon outlines", [outline(rect(.08, .08, .92, .92)), outline(HEXAGON, "#ff40a0")]),
    ("4 mixed outlines", [outline(rect(.05, .05, .47, .47), style="solid", width=4, halo=12),
                          outline(rect(.53, .05, .95, .47), "#ff40a0"),
                          outline(rect(.05, .53, .47, .95), "#ffd030", style="dashes", width=5, halo=10),
                          outline(rect(.53, .53, .95, .95), style="rainbow", width=4, halo=16)]),
    ("1 echo outline", [outline(rect(.08, .08, .92, .92), style="echo", width=3, halo=20, count=6)]),
    ("1 lightning, halo 40", [outline(rect(.08, .08, .92, .92), style="lightning", width=3, halo=40)]),
    ("frame over a colour zone", [dict(COLOUR, points=rect(0, 0, 1, 1), frame={"color": "#ffffff"})]),
)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", default="800x600", help="output size, WIDTHxHEIGHT")
    ap.add_argument("--n", type=int, default=30, help="measured frames per case")
    args = ap.parse_args()
    width, height = dimensions(args.mode)
    clock = [0.0]
    store = Store(clock=lambda: clock[0])
    with pbuffer(width, height):
        renderer = Renderer("bench", store, Path("neon.glsl"))
        renderer.init(width, height)
        store.tempo({"action": "configure", "tempo": {"enabled": False}})
        store.configure({"duration": 600, "base": {"deckA": "neon", "mix": 0, "text": ""}, "outputs": [{}]})
        store.transport({"action": "play"})
        frame = 0

        def measure(path):
            nonlocal frame
            output_gl.STROKE_PATH = path
            samples = []
            for i in range(4 + args.n):
                started = time.perf_counter()
                renderer.render(frame, clock[0])
                GL.glFinish()
                if i >= 4:
                    samples.append((time.perf_counter() - started) * 1000)
                frame += 1
                clock[0] += .04
            assert GL.glGetError() == GL.GL_NO_ERROR
            samples.sort()
            return statistics.median(samples), samples[math.ceil(.95 * len(samples)) - 1]

        print(f"{GL.glGetString(GL.GL_RENDERER).decode()}, {width}x{height}, {args.n} frames, ms median / p95")
        print(f"{'case':26s}" + "".join(f"{path:>16s}" for path in PATHS))
        for name, zones in CASES:
            store.output({"action": "set", "index": 0, "patch": {"zones": zones}})
            row = [measure(path) for path in PATHS]
            print(f"{name:26s}" + "".join(f"{median:8.1f} /{high:6.1f}" for median, high in row), flush=True)


if __name__ == "__main__":
    main()
