#!/usr/bin/env python3
"""Filter the catalog by real cadence in DRM/KMS with a deck and manual quality."""

import argparse
import hashlib
import json
import os
import signal
import sys
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shaders", type=Path)
    parser.add_argument("resultados", type=Path, help="Resumable JSONL for the same batch and mode")
    parser.add_argument("--motor", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--mode", default="1280x720")
    parser.add_argument("--device", type=Path)
    parser.add_argument("--connector", type=int)
    parser.add_argument("--refresh", type=int, default=60)
    parser.add_argument("--fps", type=float, default=25.0)
    parser.add_argument("--ventanas", type=int, default=2)
    parser.add_argument("--intervalos", type=int, default=18)
    args = parser.parse_args()
    if args.ventanas < 1 or args.intervalos < 1 or args.fps <= 0:
        parser.error("use a positive threshold, number of windows and intervals")
    try:
        size = tuple(int(value) for value in args.mode.split("x"))
        if len(size) != 2 or min(size) < 1:
            raise ValueError()
    except ValueError:
        parser.error("--mode must have the format WIDTHxHEIGHT")

    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.motor.resolve()))
    import decks
    import renderer
    from show import Store

    decks.SHADERS_DIR = str(args.shaders.resolve())
    ids = sorted(path.stem for path in args.shaders.glob("*.glsl"))
    if args.resultados.exists():
        completed = {json.loads(line)["id"] for line in args.resultados.read_text().splitlines()}
        ids = [shader_id for shader_id in ids if shader_id not in completed]
    if not ids:
        return 0

    store = Store()
    store.update({"text": "", "mix": 0.0, "deckA": "neon"})
    pending = iter(ids)
    completed_count = 0

    with args.resultados.open("a", encoding="utf-8", buffering=1) as results:
        class BenchRenderer(renderer.Renderer):
            def init(self, width, height):
                if (width, height) != size:
                    raise RuntimeError(f"DRM opened {width}x{height}, expected {args.mode}")
                super().init(width, height)
                self.next_shader()

            def next_shader(self):
                self.shader_id = next(pending, None)
                if self.shader_id is None:
                    os.kill(os.getpid(), signal.SIGTERM)
                    return
                print(f"midiendo {self.shader_id}", file=sys.stderr, flush=True)
                self.store.set_shader(self.shader_id)
                self.first_frame = None
                self.window_start = None
                self.windows = []

            def record(self, error=None):
                nonlocal completed_count
                source = args.shaders / f"{self.shader_id}.glsl"
                result = {
                    "id": self.shader_id,
                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                    "fps": self.windows,
                    "aprobado": not error and len(self.windows) == args.ventanas
                    and min(self.windows) >= args.fps,
                    "error": error,
                }
                results.write(json.dumps(result, ensure_ascii=False) + "\n")
                completed_count += 1
                self.next_shader()

            def render(self, frame, time):
                start = perf_counter()
                super().render(frame, time)
                if self.shader_id is None:
                    return
                if self.first_frame is None:
                    self.first_frame = frame
                    self.warm_start = perf_counter()
                    source = self.store.state()["render"]["fuentes"].get("neon", {})
                    if source.get("error") or source.get("shader") != self.shader_id:
                        self.record(source.get("error") or "the requested shader did not become active")
                    return
                if self.window_start is None:
                    if frame - self.first_frame >= 10 or start - self.warm_start >= 0.4:
                        self.window_start = (frame, start)
                    return
                previous_frame, previous_start = self.window_start
                intervals = frame - previous_frame
                elapsed = start - previous_start
                # If it ran out of time even with fewer intervals, this window already fails.
                if intervals >= args.intervalos or elapsed > args.intervalos / args.fps:
                    self.windows.append(intervals / elapsed)
                    self.window_start = (frame, start)
                    if self.windows[-1] < args.fps or len(self.windows) == args.ventanas:
                        self.record()

        renderer.Renderer = BenchRenderer
        renderer.run(store, SimpleNamespace(
            shader=args.motor / "neon.glsl", output=0, device=args.device,
            mode=args.mode, connector=args.connector, refresh=args.refresh, frames=None,
        ))
    if completed_count != len(ids):
        print(f"The render finished after {completed_count} of {len(ids)} shaders.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
