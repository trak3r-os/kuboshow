#!/usr/bin/env python3
"""Pixels and times of the shaders, demos, models and original sources."""
import argparse
import ctypes
import statistics
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

from glreal import GL, H, W, glReadPixels
from mesa import pbuffer
from renderer import Renderer
from show import Store
from test_content import DEMOS, GENERATIVE_DEMO, GENERATIVE_SHADERS, SHADERS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mosaico", type=Path, help="writes a mosaic of the shaders")
    args = parser.parse_args()
    clock = [0.]
    store = Store(clock=lambda: clock[0])
    with pbuffer(W, H):
        render = Renderer("prueba", store, Path("neon.glsl"))
        render.init(W, H)
        rgba = ctypes.create_string_buffer(W * H * 4)
        frame = 0

        def draw():
            nonlocal frame
            render.render(frame, clock[0])
            frame += 1
            clock[0] += .04
            GL.glFinish()

        def read():
            assert GL.glGetError() == 0
            assert not store.state()["render"]["error"], store.state()["render"]
            glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
            image = Image.frombytes("RGBA", (W, H), rgba.raw)
            return image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")

        def check(image):
            assert max(ImageStat.Stat(image).stddev) > 7, "image without contrast"

        images = []
        store.update({"text": "", "deckA": "neon"})
        for ident in SHADERS + GENERATIVE_SHADERS:
            render._decks.liberar()
            store.set_shader(ident)
            for _ in range(4):
                draw()
            initial = read()
            check(initial)
            samples = []
            for _ in range(18):
                before = time.perf_counter()
                draw()
                samples.append((time.perf_counter() - before) * 1000)
            result = read()
            assert ImageChops.difference(initial, result).getbbox(), ident
            print(f"{ident}: {statistics.median(samples):.2f} ms, signal and animation")
            images.append(result.resize((272, 153), Image.Resampling.LANCZOS))

        if args.mosaico:
            card = Image.new("RGB", (3 * 272, 3 * 177), "#0f141b")
            draw_labels = ImageDraw.Draw(card)
            for i, (ident, image) in enumerate(zip(SHADERS, images)):
                x, y = (i % 3) * 272, (i // 3) * 177
                card.paste(image, (x, y))
                draw_labels.text((x + 8, y + 157), ident.replace("_", " "), fill="#f0f4f8")
            card.save(args.mosaico)

        for name in (*DEMOS, GENERATIVE_DEMO):
            status = store.demo(name)
            states = []
            for index in range(len(status["show"]["cues"])):
                store.scene({"action": "launch", "index": index})
                clock[0] += 1.26
                draw()
                image = read()
                check(image)
                states.append(image.tobytes())
            assert len(set(states)) == len(states), name
            print(f"{name}: three drawn cues")

        store.tempo({"action": "configure", "tempo": {"enabled": False}})
        store.update({"deckA": "text", "mix": 0, "text": "ORBIT €", "material": "esmalte"})
        store.update({"font": "sans"})
        draw()
        sans = read()
        store.update({"font": "serif"})
        draw()
        serif = read()
        check(serif)
        assert ImageChops.difference(sans, serif).getbbox()
        print("OK DejaVu Sans and Serif with accent and euro")


if __name__ == "__main__":
    main()
