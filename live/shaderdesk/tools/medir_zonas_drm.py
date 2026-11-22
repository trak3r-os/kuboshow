#!/usr/bin/env python3
"""Measure what projection zones cost per frame on the real DRM/KMS output.

The DRM loop is paced, so frame rate hides spare time. This times the render call plus glFinish instead
and prints the median and p95 for each scenario, with the baseline subtracted.

Run on the Pi with the desk stopped:
  ~/kuboshow-shader/bin/python tools/medir_zonas_drm.py --device /dev/dri/by-path/platform-gpu-card
"""

import argparse
import os
import signal
import statistics
import sys
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

WARM = 12      # frames dropped after a scenario change (compile, texture allocation)
SAMPLES = 60   # timed frames per scenario


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def scenarios(cheap, mid, heavy, other):
    full, small = rect(0.02, 0.02, 0.98, 0.98), rect(0.1, 0.1, 0.45, 0.45)
    grid = [rect(0.03 + c * 0.24, 0.03 + r * 0.24, 0.24 + c * 0.24, 0.24 + r * 0.24)
            for r in range(4) for c in range(4)]

    def shader(name, points):
        return {"mode": "shader", "shader": name, "points": points}

    def line(points, style="solid", **extra):
        return {"mode": "outline", "points": points, "outline": {"style": style, **extra}}

    return [
        ("baseline (no zones)", []),
        ("1 color zone, full-size", [{"mode": "color", "points": full}]),
        ("1 color zone, small", [{"mode": "color", "points": small}]),
        ("1 outline solid, small zone", [line(small)]),
        ("1 outline solid, large", [line(full)]),
        ("1 outline lightning, halo 40", [line(full, "lightning", halo=40, width=6)]),
        ("1 outline echo, halo 40", [line(full, "echo", halo=40, count=6)]),
        ("4 outlines mixed", [line(rect(.05, .05, .5, .5), "chase"), line(rect(.5, .05, .95, .5), "dashes"),
                              line(rect(.05, .5, .5, .95), "sparkle"), line(rect(.5, .5, .95, .95), "rainbow")]),
        ("16 outlines solid", [line(points) for points in grid]),
        ("1 shader zone (cheap), small zone", [shader(cheap, small)]),
        ("1 shader zone (cheap), full-size zone", [shader(cheap, full)]),
        ("1 shader zone (mid), small zone", [shader(mid, small)]),
        ("1 shader zone (heavy), small zone", [shader(heavy, small)]),
        ("1 shader zone (heavy), full-size zone", [shader(heavy, full)]),
        ("1 shader zone (cheap), tiny zone", [shader(cheap, rect(.1, .1, .15, .15))]),
        ("2 shader zones (cheap + mid)", [shader(cheap, small), shader(mid, rect(.5, .5, .9, .9))]),
        ("3 shader zones (cheap + other + mid)", [shader(cheap, small), shader(other, rect(.5, .1, .9, .4)),
                                                  shader(mid, rect(.5, .5, .9, .9))]),
        ("2 shader zones + 4 outlines", [shader(cheap, small), shader(mid, rect(.5, .5, .9, .9)),
                                         line(small, "chase"), line(rect(.5, .5, .9, .9), "dashes"),
                                         line(rect(.5, .1, .9, .4), "sparkle"), line(rect(.1, .5, .45, .9), "echo")]),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motor", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--mode", default="800x600")
    parser.add_argument("--device", type=Path)
    parser.add_argument("--connector", type=int)
    parser.add_argument("--refresh", type=int, default=60)
    parser.add_argument("--cheap", default="sierpinski_checkerboard")
    parser.add_argument("--mid", default="neon_plasma_orb")
    parser.add_argument("--heavy", default="hyperbolic_poincare")
    parser.add_argument("--other", default="smooth_gradient_sine_tim")
    parser.add_argument("--only", action="append", help="run only scenarios whose name contains this text (repeatable)")
    args = parser.parse_args()
    size = tuple(int(value) for value in args.mode.split("x"))

    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.motor.resolve()))
    import renderer
    from show import Store

    plan = scenarios(args.cheap, args.mid, args.heavy, args.other)
    if args.only:
        plan = plan[:1] + [item for item in plan[1:] if any(text in item[0] for text in args.only)]
    store = Store()
    state = {"index": -1, "frames": 0, "times": []}
    rows = []

    def configure(index):
        name, zones = plan[index]
        store.configure({"duration": 600, "base": {"deckA": "neon", "mix": 0.0, "text": ""},
                         "outputs": [{"zones": zones}]})
        state.update(index=index, frames=0, times=[])
        print(f"measuring {name}", file=sys.stderr, flush=True)

    class ZoneBench(renderer.Renderer):
        def init(self, width, height):
            if (width, height) != size:
                raise RuntimeError(f"DRM opened {width}x{height}, expected {args.mode}")
            super().init(width, height)
            configure(0)

        def render(self, frame, time):
            if state["index"] >= len(plan):
                return super().render(frame, time)
            start = perf_counter()
            super().render(frame, time)
            self._gl.glFinish()
            elapsed = (perf_counter() - start) * 1000
            state["frames"] += 1
            if state["frames"] > WARM:
                state["times"].append(elapsed)
            if len(state["times"]) >= SAMPLES:
                times = sorted(state["times"])
                rows.append((plan[state["index"]][0], statistics.median(times), times[int(len(times) * 0.95) - 1]))
                if state["index"] + 1 < len(plan):
                    configure(state["index"] + 1)
                else:
                    state["index"] = len(plan)
                    os.kill(os.getpid(), signal.SIGTERM)

    renderer.Renderer = ZoneBench
    renderer.run(store, SimpleNamespace(
        shader=args.motor / "neon.glsl", output=0, device=args.device, mode=args.mode,
        connector=args.connector, refresh=args.refresh, frames=None))

    base = rows[0][1] if rows else 0
    print(f"\n{args.mode} on DRM, ms per frame (render + glFinish); budget at 25 fps = 40 ms")
    print(f"{'scenario':44} {'median':>8} {'p95':>8} {'extra':>8}")
    for name, median, p95 in rows:
        print(f"{name:44} {median:8.1f} {p95:8.1f} {median - base:8.1f}")
    return 0 if len(rows) == len(plan) else 1


if __name__ == "__main__":
    raise SystemExit(main())
