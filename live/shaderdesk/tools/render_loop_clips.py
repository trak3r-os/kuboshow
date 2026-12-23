#!/usr/bin/env python3
"""Bake shaders into seamless MP4 loops for the clip library.

Usage (on a PC with a GPU, from live/shaderdesk):
    python3 tools/render_loop_clips.py SHADERS OUT [--ids a,b] [--size 960x540] [--seconds 3] [--fps 25]

For shaders that are too heavy to run live on the Pi. Knobs stay at their defaults. The report,
OUT/report.jsonl, has the brightness, contrast and motion of each clip and `seam`: the difference between
the first frame and the one that would follow the last, relative to the usual difference between
neighbouring frames (about 1 or less is a clean loop). Finished ids are skipped on the next run.
Frames are drawn in tiles, so a slow shader does not trip the GPU watchdog or freeze the desktop."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("shaders", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ids", default="")
    parser.add_argument("--size", default="960x540")
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument("--fps", type=int, default=25)
    parser.add_argument("--crf", type=int, default=21)
    parser.add_argument("--tiles", type=int, default=4, help="tiles per side")
    parser.add_argument("--budget", type=float, default=60.0, help="skip a shader whose clip would take longer (s)")
    args = parser.parse_args()
    width, height = map(int, args.size.split("x"))
    count = round(args.seconds * args.fps)

    import ctypes
    import numpy as np
    from PIL import Image
    import glshim
    gl = glshim.abrir(width, height)
    glshim.instalar_shaderbang()
    import decks
    print("GL:", gl.descripcion, file=sys.stderr)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "posters").mkdir(exist_ok=True)
    report = args.out / "report.jsonl"
    done = {json.loads(line)["id"] for line in report.read_text().splitlines()} if report.exists() else set()
    ids = args.ids.split(",") if args.ids else sorted(p.stem for p in args.shaders.glob("*.glsl"))
    scissor = gl.g.glScissor
    enable, disable = gl.g.glEnable, gl.g.glDisable
    pixels = ctypes.create_string_buffer(width * height * 4)

    def draw(program, index):
        gl.glUseProgram(program)
        for name, *value in (("iResolution", float(width), float(height), 1.0), ("iTime", index / args.fps),
                             ("hue", 0.5), ("level", 0.7), ("speed", 1.0),
                             *((f"mando{n}", 0.5) for n in range(1, 5))):
            where = gl.glGetUniformLocation(program, name)
            if where >= 0:
                getattr(gl, f"glUniform{len(value)}f")(where, *value)
        where = gl.glGetUniformLocation(program, "iFrame")
        if where >= 0:
            gl.glUniform1i(where, index)
        gl.glViewport(0, 0, width, height)
        enable(0x0C11)
        n = args.tiles
        for y in range(n):
            for x in range(n):
                x0, y0 = width * x // n, height * y // n
                scissor(x0, y0, width * (x + 1) // n - x0, height * (y + 1) // n - y0)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
                gl.g.glFinish()
        disable(0x0C11)
        gl.g.glReadPixels(0, 0, width, height, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, pixels)
        return np.frombuffer(pixels, np.uint8).reshape(height, width, 4)[::-1, :, :3].copy()

    with report.open("a", buffering=1) as log:
        for ident in ids:
            if ident in done:
                continue
            row, program, encoder = {"id": ident}, None, None
            target = args.out / f"{ident}.mp4"
            partial = args.out / f"{ident}.part"
            try:
                source = (args.shaders / f"{ident}.glsl").read_text()
                start = time.time()
                program = decks.compilar_programa(gl, decks.VERTICE_PANTALLA, decks._PREAMBULO_SHADERTOY + source + "\n")
                draw(program, 0)
                row["compile_s"] = round(time.time() - start, 2)
                start = time.time()
                first = draw(program, 0)
                row["frame_ms"] = round((time.time() - start) * 1000, 1)
                if row["frame_ms"] * count / 1000 > args.budget:
                    raise RuntimeError(f"over the time budget ({row['frame_ms']} ms per frame)")
                encoder = subprocess.Popen(
                    ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", args.size,
                     "-r", str(args.fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
                     "-threads", "4", "-pix_fmt", "yuv420p", "-g", str(args.fps), "-bf", "0", "-colorspace", "bt709",
                     "-vf", "scale=out_color_matrix=bt709", "-movflags", "+faststart", "-f", "mp4", str(partial)],
                    stdin=subprocess.PIPE)
                steps, previous = [], None
                poster = round(1.2 * args.fps) if args.seconds > 1.2 else 0
                for index in range(count):
                    frame = first if index == 0 else draw(program, index)
                    encoder.stdin.write(frame.tobytes())
                    small = frame[::4, ::4].astype(np.float32) / 255
                    if previous is not None:
                        steps.append(float(np.abs(small - previous).mean()))
                    if index == poster:
                        row.update(mean=round(float(small.mean()), 4), std=round(float(small.std()), 4))
                        Image.fromarray(frame).resize((320, 180), Image.LANCZOS).save(
                            args.out / "posters" / f"{ident}.jpg", quality=82)
                    previous = small
                encoder.stdin.close()
                if encoder.wait():
                    raise RuntimeError("ffmpeg failed")
                wrap = float(np.abs(first[::4, ::4].astype(np.float32) / 255 - previous).mean())
                row.update(motion=round(float(np.mean(steps)), 5), seam=round(wrap / max(float(np.percentile(steps, 90)), 1e-4), 2),
                           bytes=partial.stat().st_size)
                partial.rename(target)
            except Exception as error:
                row["error"] = str(error)[:300]
                if encoder and encoder.poll() is None:
                    encoder.kill()
                partial.unlink(missing_ok=True)
            finally:
                if program:
                    gl.glDeleteProgram(program)
            log.write(json.dumps(row) + "\n")
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
