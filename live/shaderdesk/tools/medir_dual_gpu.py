#!/usr/bin/env python3
"""Measures the GPU cost of two 720p projections with overlap and mesh on a Pi."""
import argparse
import hashlib
import json
import os
import sys
from functools import partial
from pathlib import Path
from time import perf_counter


def apply_geometry(store, layout):
    layout(store)
    for index, offset in enumerate((.036, -.028)):
        points = [[offset * (1 - abs(x - 4) / 4), .018 * (y - 4) / 4] for y in range(9) for x in range(9)]
        store.output({"action": "set", "index": index, "patch": {
            "warp": {"cols": 9, "rows": 9, "points": points},
            "corners": [[.02, .015], [-.01, .025], [-.02, -.02], [.01, -.03]],
        }})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shaders", type=Path)
    parser.add_argument("resultados", type=Path)
    parser.add_argument("--motor", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()

    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.motor.resolve()))
    import decks
    from dual_drm import _layout, _OVERLAP, _PROJECTION_SCALE, bind_target, blit_output
    from mesa import pbuffer
    from renderer import Renderer
    from show import Store

    sources = sorted(args.shaders.glob("*.glsl"))
    if args.resultados.is_file():
        done = {json.loads(line)["id"] for line in args.resultados.read_text().splitlines()}
        sources = [path for path in sources if path.stem not in done]

    display = (1280, 720)
    projection = tuple(round(size * _PROJECTION_SCALE) for size in display)
    canvas = (round(display[0] * (2 - _OVERLAP)), display[1])
    store = Store()
    apply_geometry(store, _layout)
    store.quality({"mode": "manual", "scale": .5})
    store.update({"text": "", "mix": 0.0})
    decks.SHADERS_DIR = str(args.shaders.resolve())

    sample_times = [t + i / 25 for t in (1.0, 5.0, 12.0) for i in range(4)]
    with pbuffer(*display), args.resultados.open("a", encoding="utf-8", buffering=1) as results:
        renderer = Renderer("dual GPU measurement", store, args.motor / "neon.glsl")
        gl = renderer._ensure_gl()
        targets = [decks.crear_fbo(gl, *projection)[0] for _ in range(2)]
        displays = [decks.crear_fbo(gl, *display)[0] for _ in range(2)]
        binds = [(i, partial(bind_target, gl, fbo, *projection)) for i, fbo in enumerate(targets)]
        renderer.init(*projection, binds, canvas)

        def render(frame, time):
            start = perf_counter()
            renderer.render(frame, time)
            for source, target in zip(targets, displays):
                blit_output(gl, source, target, projection, display)
            gl.glFinish()
            return (perf_counter() - start) * 1000

        for path in sources:
            renderer._decks.liberar()
            renderer._time = renderer._last_seconds = 0.0
            store.set_shader(path.stem)
            for frame in range(7):
                render(frame, frame / 25)
            active = store.state()["render"]["fuentes"].get("neon", {})
            error = active.get("error")
            ms = None
            if not error and active.get("shader") == path.stem:
                samples = [render(frame, t) for frame, t in enumerate(sample_times, start=7)]
                ms = max(samples)  # P95 by closest range for 12 samples.
            else:
                error = error or "the requested shader did not become active"
            row = {"id": path.stem, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                   "ms_p95": ms, "error": error}
            results.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
