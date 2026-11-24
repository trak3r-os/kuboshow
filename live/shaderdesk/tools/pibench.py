#!/usr/bin/env python3
"""Measures the cost per frame of 3D objects (model x material) and 3D text (fonts).

Without numpy: works on the Raspberry Pi. Budget at 25 fps: 40 ms per frame.
Usage: python tools/pibench.py [--n 20] [--solo objetos|texto|captura]
"""
import argparse
import statistics
import time
from pathlib import Path

import ctypes

from PIL import Image, ImageStat

from glreal import GL, H, W, glReadPixels
from mesa import pbuffer
from renderer import Renderer
from show import Store
from model import PARAMS


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--png", help="folder to save each measured frame")
    ap.add_argument("--solo", choices=("objetos", "texto", "captura"))
    ap.add_argument("--shader", default="refraccion_circuitos", help="shader for --solo captura (with iChannel0)")
    args = ap.parse_args()
    clock = [0.]
    store = Store(clock=lambda: clock[0])
    with pbuffer(W, H):
        render = Renderer("prueba", store, Path("neon.glsl"))
        render.init(W, H)
        frame = 0

        def medir(**ajustes):
            nonlocal frame
            store.update(ajustes)
            muestras = []
            for i in range(4 + args.n):
                t0 = time.perf_counter()
                render.render(frame, clock[0])
                GL.glFinish()
                if i >= 4:
                    muestras.append((time.perf_counter() - t0) * 1000)
                frame += 1
                clock[0] += .04
                if args.solo == "captura":
                    time.sleep(.04)
            err = store.state()["render"]["error"]
            rgba = ctypes.create_string_buffer(W * H * 4)
            glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
            img = Image.frombytes("RGBA", (W, H), rgba.raw).convert("L").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            if args.png:
                img.save("%s/%s.png" % (args.png, "_".join(str(v) for v in ajustes.values() if v not in (0, "KUBOSHOW"))))
            if not err and max(ImageStat.Stat(img).stddev) < 3:
                err = "image without contrast (does not draw?)"
            return statistics.median(muestras), max(muestras), err

        store.tempo({"action": "configure", "tempo": {"enabled": False}})
        base = {"deckA": "object", "mix": 0, "text": "KUBOSHOW"}
        if args.solo == "captura":
            print("== capturer (deck live and shader channel; waits of 40 ms between frames) ==")
            store.set_shader(args.shader)
            time.sleep(1.5)                       # deja arrancar ffmpeg
            for etiqueta, ajustes in (
                    ("deck live", dict(deckA="live", mix=0, video="captura0")),
                    ("shader ch0", dict(deckA="neon", mix=0, ch0="video:captura0"))):
                m, mx, err = medir(**ajustes)
                print(f"{etiqueta:18s} {m:6.1f} ms (max {mx:5.1f}) {err or ''}")
            print(store.state()["render"].get("decks") or "")
            return
        if args.solo != "texto":
            print("== objetos (material cian) ==")
            for modelo in PARAMS["model"]["options"]:
                m, mx, err = medir(**base, model=modelo, material="cian")
                print(f"{modelo:18s} {m:6.1f} ms (max {mx:5.1f}) {err or ''}")
            print("== materials (torus model) ==")
            for mat in PARAMS["material"]["options"]:
                m, mx, err = medir(**base, model="torus", material=mat)
                print(f"{mat:18s} {m:6.1f} ms (max {mx:5.1f}) {err or ''}")
        if args.solo != "objetos":
            print("== texto 3D (material esmalte) ==")
            for fuente in PARAMS["font"]["options"]:
                m, mx, err = medir(deckA="text", mix=0, text="KUBOSHOW", material="esmalte", font=fuente)
                print(f"{fuente:18s} {m:6.1f} ms (max {mx:5.1f}) {err or ''}")


if __name__ == "__main__":
    main()
