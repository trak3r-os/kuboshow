"""Tabla de rendimiento EGL para shaders y combinaciones de decks."""
import itertools
import math
import shutil
import sys
import time
from importlib.util import find_spec
from pathlib import Path

import catalog
from mesa import dimensions, pbuffer
from show import Store


def _run_case(store, renderer, n, start, with_video):
    gl = renderer._gl
    for frame in range(start, start + 4):
        renderer.render(frame, frame / 25)
        gl.glFinish()

    if with_video:
        ready = time.monotonic() + 2
        source = renderer._decks._ent["live"].inst
        while source._video is not None and not source._video.mostrados and time.monotonic() < ready:
            time.sleep(.02)
            renderer.render(start + 3, (start + 3) / 25)
            gl.glFinish()
        if source._video is None or not source._video.mostrados:
            return 0., 0., 0., "El vídeo de muestra no entregó fotogramas."

    times = []
    for frame in range(start + 4, start + n + 4):
        t0 = time.perf_counter()
        renderer.render(frame, frame / 25)
        gl.glFinish()
        times.append((time.perf_counter() - t0) * 1000)

    mean = sum(times) / n
    p95 = sorted(times)[math.ceil(.95 * n) - 1]
    return mean, p95, 1000 / mean, store.state()["render"]["error"]


def _cases(shader_dir):
    deck_sources = ("grid", "texture", "object", "text")
    if catalog.nombres_video() and (find_spec("av") or (shutil.which("ffmpeg") and shutil.which("ffprobe"))):
        deck_sources += ("live",)
    ids = ["neon", *(e["id"] for e in catalog.scan(shader_dir) if catalog.runnable(e))]
    for ident in ids:
        yield ident, ident, "neon", "object", 0.
    for deck in deck_sources:
        yield deck, "neon", deck, deck, 0.
    for a, b in itertools.combinations(("neon", *deck_sources), 2):
        yield a + " + " + b, "neon", a, b, .5


def run(args):
    from renderer import Renderer, SHADERS_DIR

    if not 1 <= args.bench <= 10000:
        print("--bench espera entre 1 y 10000 fotogramas", file=sys.stderr)
        return 2
    w, h = dimensions(args.mode)
    store = Store()
    print(f"{w}×{h} · {args.bench} fotogramas medidos por caso")
    print(f"{'Caso':<30} {'Media ms':>10} {'P95 ms':>10} {'FPS':>8}")
    failures = False
    with pbuffer(w, h):
        renderer = Renderer("bench", store, Path(args.shader))
        renderer.init(w, h)
        try:
            for i, (label, shader, a, b, mix) in enumerate(_cases(SHADERS_DIR)):
                renderer._decks.liberar()
                store.set_shader(shader)
                store.update({"deckA": a, "deckB": b, "mix": mix})
                mean, p95, fps, error = _run_case(store, renderer, args.bench, i * (args.bench + 4), "live" in (a, b))
                print(f"{label:<30} {mean:>10.3f} {p95:>10.3f} {fps:>8.1f}", flush=True)
                if error:
                    failures = True
                    print(f"  Error: {error}", file=sys.stderr)
        finally:
            renderer._decks.liberar()
    return int(failures)
