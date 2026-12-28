#!/usr/bin/env python3
"""Deterministic offline render of a saved KuboShow show JSON to MP4.

Renders exact integer frames at exact integer FPS from a saved show JSON,
optionally muxing an original song (WAV/MP3). Uses the real Renderer and
pbuffer context. Does not touch a running server, does not create UI, does
not overwrite an existing target, and does not use external preview plugins.

If the show depends on a live camera source that cannot be replayed offline,
this tool fails explicitly (no invented replay path).

Usage:
    python tools/render_show.py SHOW.json OUT.mp4 \
        --start 0 --frames 300 --fps 25 \
        --orientation landscape|vertical \
        --song song.wav \
        --output-index 0
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants / helpers
# ---------------------------------------------------------------------------

LANDSCAPE = (1280, 720)
VERTICAL = (720, 1280)


def parse_orientation(value):
    v = value.lower()
    if v == "landscape":
        return LANDSCAPE
    if v == "vertical":
        return VERTICAL
    raise argparse.ArgumentTypeError("orientation must be landscape or vertical")


def load_show(path):
    p = Path(path)
    if not p.is_file():
        raise SystemExit(f"show JSON not found: {p}")
    with p.open("r", encoding="utf-8") as f:
        doc = json.load(f)
    if not isinstance(doc, dict):
        raise SystemExit("show JSON must be an object")
    return doc


def check_camera_replay(doc, media=None):
    from catalog import is_camera, uses_camera

    shaders = Path(__file__).resolve().parents[1] / "shaders"
    for entry in [doc, *(doc.get("scenes") or [])]:
        if not isinstance(entry, dict):
            continue
        base = {**(doc.get("base") or {}), **(entry.get("base") or {})}
        layers = entry.get("layers", doc.get("layers")) or []
        if layers:
            for layer in layers:
                if layer.get("enabled", True) and layer.get("source") == "live":
                    params = {**base, **layer.get("params", {})}
                    if not params.get("clip") and is_camera(params.get("video")):
                        raise SystemExit("Camera replay detected: live layer with camera input")
                elif (layer.get("enabled", True) and layer.get("source") == "neon"
                      and uses_camera(shaders, layer.get("shader") or entry.get("shader") or doc.get("shader"))):
                    raise SystemExit("Camera replay detected: layer with a camera shader")
        elif (not base.get("clip") and is_camera(base.get("video"))
              and "live" in (base.get("deckA"), base.get("deckB"))):
            raise SystemExit("Camera replay detected: live deck with camera input")
        elif "neon" in (base.get("deckA", "neon"), base.get("deckB")) and uses_camera(shaders, entry.get("shader")):
            raise SystemExit("Camera replay detected: camera shader")
    from portable_show import _collect_clip_names
    for name in _collect_clip_names(doc):
        if media is None or media.resolve(name) is None:
            raise SystemExit(f"Missing local clip: {name}. Use --data with the show library.")


def clean_output(doc):
    from model import _default_output, PARAMS
    doc['outputs'] = [_default_output()]
    legacy_keys = {'left', 'right', 'top', 'bottom', 'cropStart', 'cropEnd', 'keystone', 'gamma'}
    for base in [doc.get('base')] + [s.get('base') for s in doc.get('scenes', []) if isinstance(s, dict)]:
        if not isinstance(base, dict):
            continue
        for key in list(base.keys()):
            if key in legacy_keys and key in PARAMS:
                base[key] = PARAMS[key]['default']
    if 'tracks' in doc:
        doc['tracks'] = [track for track in doc['tracks'] if track.get('param') not in legacy_keys]
    return doc


def ensure_not_overwrite(target):
    if target.exists():
        raise SystemExit(f"refusing to overwrite existing target: {target}")


def ffmpeg_available():
    return shutil.which("ffmpeg") is not None


# ---------------------------------------------------------------------------
# Renderer / pbuffer integration
# ---------------------------------------------------------------------------

def render_frames(doc, width, height, start, frames, fps, output_index, media=None):
    from show import Store
    from renderer import Renderer
    from mesa import pbuffer

    now = [0.0]
    store = Store(clock=lambda: now[0], media=media)
    store._load_show(doc)
    store.transport({'action': 'play'})

    with pbuffer(width, height):
        renderer = Renderer("render_show", store, Path("neon.glsl"), output_index=output_index, offline=True)
        renderer.init(width, height)
        gl = renderer._gl

        try:
            for i in range(start + frames):
                now[0] = i / fps
                renderer.render(i, i / fps)
                if i < start:
                    continue
                raw = (gl.GLubyte * (width * height * 4))()
                gl.glReadPixels(0, 0, width, height, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, raw)
                yield flip_rgba(bytes(raw), width, height)
        finally:
            renderer._output.release()


def verify_loop(frames, count):
    if count <= 0:
        raise ValueError("count must be a positive integer")

    first = None
    yielded = 0

    try:
        for frame in frames:
            if yielded < count:
                if first is None:
                    first = frame
                yield frame
                yielded += 1
            else:
                endpoint = frame
                break
        else:
            raise ValueError(
                f"renderer produced only {yielded} frames; expected {count + 1}"
            )
    except StopIteration:
        raise ValueError(
            f"renderer stopped early after {yielded} frames; expected {count + 1}"
        )

    if yielded != count:
        raise ValueError(
            f"renderer produced {yielded} frames before endpoint; expected {count}"
        )

    if first is None:
        raise ValueError("no frames were produced")

    if len(first) != len(endpoint):
        raise ValueError(
            f"boundary mismatch: first frame length {len(first)} != endpoint length {len(endpoint)}"
        )

    if first == endpoint:
        return

    total_error = sum(abs(int(a) - int(b)) for a, b in zip(first, endpoint))
    mean_error = total_error / len(first)

    if mean_error > 0.10:
        raise ValueError(
            f"boundary mismatch: mean absolute component error {mean_error:.4f} exceeds 0.10"
        )


def flip_rgba(rgba, width, height):
    """Flip an RGBA buffer vertically (bottom-left GL -> top-left ffmpeg)."""
    stride = width * 4
    rows = [rgba[y * stride:(y + 1) * stride] for y in range(height)]
    rows.reverse()
    return b"".join(rows)


# ---------------------------------------------------------------------------
# ffmpeg pipe
# ---------------------------------------------------------------------------

def pipe_to_ffmpeg(frames, width, height, fps, target, song=None, audio_start=0.0):
    import tempfile

    target = Path(target)
    fd, temp = tempfile.mkstemp(suffix=".mp4", dir=str(target.parent))
    os.close(fd)

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pixel_format", "rgba",
        "-video_size", f"{width}x{height}", "-framerate", str(fps),
        "-i", "pipe:0",
    ]
    if song is not None:
        cmd += ["-ss", str(audio_start), "-i", str(song)]
    cmd += ["-map", "0:v:0"]
    if song is not None:
        cmd += ["-map", "1:a:0", "-af", "apad", "-shortest"]
    cmd += [
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-movflags", "+faststart",
        "-threads", "2",
        "-abort_on", "empty_output_stream",
        temp,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame in frames:
            proc.stdin.write(frame)
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed with exit code {rc}")
        os.link(temp, target)
    except Exception:
        try:
            proc.stdin.close()
        except Exception:
            pass
        try:
            proc.wait()
        except Exception:
            pass
        raise
    finally:
        try:
            os.unlink(temp)
        except FileNotFoundError:
            pass


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("show", help="saved show JSON")
    parser.add_argument("target", help="output MP4 (must not exist)")
    parser.add_argument("--start", type=int, default=0, help="first frame index")
    parser.add_argument("--frames", type=int, required=True, help="number of frames")
    parser.add_argument("--fps", type=int, required=True, help="exact integer FPS")
    parser.add_argument("--orientation", type=parse_orientation, default="landscape")
    parser.add_argument("--song", default=None, help="original WAV/MP3 to mux")
    parser.add_argument("--output-index", type=int, default=0)
    parser.add_argument("--clean", action="store_true", help="Reset outputs to default and zero mapping/crop/keystone parameters")
    parser.add_argument("--verify-loop", action="store_true")
    parser.add_argument("--data", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.frames <= 0:
        raise SystemExit("--frames must be positive")
    if args.fps <= 0:
        raise SystemExit("--fps must be positive")
    if args.start < 0:
        raise SystemExit("--start must be non-negative")

    target = Path(args.target)
    ensure_not_overwrite(target)

    if not ffmpeg_available():
        raise SystemExit("ffmpeg is required on PATH")

    doc = load_show(args.show)

    # Insert app live/shaderdesk into sys.path before importing show etc.
    app_live_shaderdesk = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(app_live_shaderdesk))

    from model import _default_output
    import brand_assets
    from video_library import ClipLibrary

    media = ClipLibrary(args.data) if args.data else None
    import catalog
    if args.data and catalog.user_dir() is None:        # a desk export already passes its own
        catalog.set_user_dir(args.data / "user_shaders")
    if args.data and brand_assets.directory() is None:
        brand_assets.set_dir(args.data / "brand")
    if args.data and catalog.USER_IMAGES_ENV not in os.environ:
        import user_images
        user_images.set_dir(args.data / "images")

    if args.clean:
        doc = clean_output(doc)
        args.output_index = 0

    # Validate output index
    outputs = doc.get("outputs") or [_default_output()]
    if args.output_index < 0 or args.output_index >= len(outputs):
        raise SystemExit(f"output-index {args.output_index} out of range (0-{len(outputs)-1})")

    check_camera_replay(doc, media)

    width, height = args.orientation
    frames = render_frames(doc, width, height, args.start, args.frames + int(args.verify_loop), args.fps, args.output_index, media)
    if args.verify_loop:
        frames = verify_loop(frames, args.frames)
    pipe_to_ffmpeg(frames, width, height, args.fps, target, args.song, args.start / args.fps)
    print(f"wrote {target} ({args.frames} frames @ {args.fps} fps, {width}x{height})")


if __name__ == "__main__":
    main()
