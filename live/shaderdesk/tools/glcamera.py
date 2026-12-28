#!/usr/bin/env python3
"""Pictures of the camera shaders with the practice figure (no camera needed), for whoever writes one.

    python3 tools/glcamera.py cam_hologram cam_ascii --out /tmp/sheets

draws each shader for a few seconds at 800x600 and leaves <id>.jpg with six moments of it: a dancer in front of a green
cloth, cut out, in the first four, and the same dancer in a room, without a cut-out, in the last two. It fails if a
shader does not compile, and guesses what it costs on a Pi 4 at 800x600 from the time of this GPU: with the shaders that
have been measured on both, the guess is right within a factor of three, no better. Over 30 ms is too much.

    --camera FILE|DEVICE    a video file that plays as a camera, or a real device, instead of the figure
    --cut                   with --camera: find the cloth behind the person first, and cut it out
    --set name=value        a control: mando1..4, hue, cam_zoom... may be repeated
"""
import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from PIL import Image, ImageDraw     # noqa: E402

FPS = 30
PI_4 = 135          # times slower than an Intel Iris Xe (13th gen): median of 25 shaders measured on both, from 69 to 366


class Bench:
    """A renderer whose camera and clock are in our hands."""

    def __init__(self, width=800, height=600, source=None):
        import camera
        import camera_gl
        import decks
        from renderer import Renderer
        from show import Store
        self.width, self.height, self.now, self.frame = width, height, 100.0, 0
        self.real = source is not None
        if source and os.path.isfile(source):
            os.environ[camera.FILE_ENV] = source
        self.camera = camera.install(camera.CameraDesk())
        self.camera.start()
        self.camera.command({"action": "select", "id": camera.PRACTICE if not source else
                             "file" if os.path.isfile(source) else source})
        self.store = Store(clock=lambda: self.now)
        self.store.update({"text": "", "deckA": "neon", "mix": 0.0})
        self.renderer = Renderer("camera bench", self.store, ROOT / "neon.glsl")
        self.renderer.init(width, height)
        self.gl = self.renderer._gl
        self.decks = decks
        self.stage = camera_gl.stage(self.gl)
        self.stage.clock = time.monotonic if self.real else lambda: self.now

    def shader(self, ident, **values):
        self.renderer._decks.liberar()
        self.store.set_shader(ident)
        self.store.update({f"mando{n}": 0.5 for n in range(1, 5)} | {"hue": 0.5, "cam_zoom": 1.0, "cam_x": 0.0, "cam_y": 0.0} | values)

    def run(self, seconds):
        """Milliseconds per frame, with the GPU finished."""
        times = []
        for _ in range(round(seconds * FPS)):
            started = time.perf_counter()
            self.renderer.render(self.frame, self.now)
            self.gl.glFinish()
            times.append((time.perf_counter() - started) * 1000)
            self.frame += 1
            self.now += 1 / FPS
            if self.real:
                time.sleep(max(0.0, 1 / FPS - (time.perf_counter() - started)))
        return times

    def cost(self, ident, **values):
        """Milliseconds of this GPU for the shader alone at 800x600, timed by the GPU itself: other work of the computer
        does not count."""
        import ctypes
        from OpenGL.GLES2.EXT import disjoint_timer_query as timer
        big = self.decks.Decks(self.gl, 1280, 720, msaa=0)
        self.shader(ident, **values)
        snapshot, times = self.store.snapshot(), []
        try:
            for n in range(12):
                query, spent = (ctypes.c_uint * 1)(), ctypes.c_uint64()
                timer.glGenQueriesEXT(1, query)
                timer.glBeginQueryEXT(timer.GL_TIME_ELAPSED_EXT, query[0])
                big.renderizar(snapshot, 5 + n / FPS, self.now, n, self.renderer._vao)
                timer.glEndQueryEXT(timer.GL_TIME_ELAPSED_EXT)
                self.gl.glFinish()
                timer.glGetQueryObjectui64vEXT(query[0], timer.GL_QUERY_RESULT_EXT, ctypes.byref(spent))
                times.append(spent.value / 1e6)
        finally:
            big.liberar()
        return sorted(times)[3] * (800 * 600) / (1280 * 720)

    def error(self):
        return self.renderer._decks.estado().get("error")

    def picture(self):
        import ctypes
        from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels
        data = ctypes.create_string_buffer(self.width * self.height * 4)
        glReadPixels(0, 0, self.width, self.height, 0x1908, 0x1401, data)
        return Image.frombytes("RGBA", (self.width, self.height), data.raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")


def sheet(pictures, title):
    w, h = 480, round(480 * pictures[0].height / pictures[0].width)
    page = Image.new("RGB", (w * 3, h * ((len(pictures) + 2) // 3)))
    for n, picture in enumerate(pictures):
        page.paste(picture.resize((w, h)), (n % 3 * w, n // 3 * h))
    ImageDraw.Draw(page).text((6, 4), title, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    return page


def main():
    from mesa import dimensions, pbuffer
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", default="800x600")
    parser.add_argument("--camera")
    parser.add_argument("--cut", action="store_true")
    parser.add_argument("--set", action="append", default=[], metavar="name=value")
    args = parser.parse_args()
    values = {name: float(value) for name, value in (item.split("=") for item in args.set)}
    args.out.mkdir(parents=True, exist_ok=True)
    failed = 0
    size = dimensions(args.mode)
    with pbuffer(*size):
        bench = Bench(*size, source=args.camera)
        if args.cut and args.camera:
            bench.shader("cam_plain")
            bench.camera.look("picture")            # what makes the renderer draw it
            bench.run(1)
            bench.camera.picture_wait = 0           # this thread is the renderer
            bench.camera.command({"action": "green"})
        for ident in args.ids:
            pictures, cost = [], []
            for key, moments in ((None, 6),) if args.camera else (("color", 4), ("none", 2)):
                if key:
                    bench.camera.command({"action": "set", "values": {"key": key}})
                bench.shader(ident, **values)
                bench.run(1.5)
                for _ in range(moments):
                    bench.run(0.8)
                    pictures.append(bench.picture())
                cost.append("%.0f ms %s" % (bench.cost(ident, **values) * PI_4, {"color": "cut out", "none": "in a room"}.get(key, "")))
            error = bench.error()
            failed += bool(error)
            print("%-28s %s" % (ident, "ERROR " + error if error else
                                "on a Pi 4 about " + ", ".join(cost)), flush=True)
            sheet(pictures, ident).save(args.out / (ident + ".jpg"), quality=88)
        bench.camera.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
