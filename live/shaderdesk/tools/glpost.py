#!/usr/bin/env python3
"""Comparación de píxeles y coste de las variantes de posproceso en Mesa."""
import argparse
import ctypes
import statistics
import time
from pathlib import Path
from unittest.mock import patch

from glreal import GL, H, W, glReadPixels
from decks import Neon, crear_fbo
from effects import EFFECTS
from mesa import pbuffer
from renderer import Renderer
from show import Store

SHADER = """
void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = pix / iResolution.xy;
    vec3 grad = vec3(uv.x, uv.y * 0.7, abs(uv.x - uv.y) * 0.7);
    float disk = 1.0 - smoothstep(0.16, 0.17, distance(uv, vec2(0.45,0.4)));
    vec3 scene = mix(grad, vec3(1.0), disk);
    if (hue < 0.2) scene = vec3(1,0,0);
    if (hue > 0.8) scene = vec3(0,0,1);
    color = vec4(scene, 1.0);
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", type=int, default=0, metavar="N")
    args = parser.parse_args()
    store = Store()
    with pbuffer(W, H), patch.object(Neon, "_cargar", return_value=SHADER):
        r = Renderer("prueba", store, Path("neon.glsl"))
        r.init(W, H)
        fbo, _ = crear_fbo(r._gl, W, H)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        store.update({"text": "", "mix": 0, "hue": .5})
        rgba = ctypes.create_string_buffer(W * H * 4)
        frame = 0

        def draw():
            nonlocal frame
            r.render(frame, frame / 25)
            frame += 1

        def pixels():
            draw()
            glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
            assert GL.glGetError() == GL.GL_NO_ERROR
            assert GL.glGetIntegerv(GL.GL_FRAMEBUFFER_BINDING) == fbo
            return rgba.raw

        baseline = pixels()
        assert r._output._post is None
        for key, _ in EFFECTS:
            if key == "feedback":
                continue
            store.update({key: 1})
            img = pixels()
            changed = sum(a != b for a, b in zip(baseline, img))
            assert changed > 1000, (key, changed)
            print(f"OK {key}: {changed} componentes cambiaron")
            store.update({key: 0})
            assert pixels() == baseline

        store.update({"feedback": 1, "hue": .1})
        assert pixels()[:3] == bytes((255, 0, 0))
        store.update({"hue": .9})
        red, green, blue = pixels()[:3]
        assert red > 50 and green == 0 and blue > 5, (red, green, blue)
        store.update({"blackout": True})
        assert pixels()[:3] == b"\0\0\0"
        store.update({"blackout": False})
        assert pixels()[:3] == bytes((0, 0, 255))
        store.update({"feedback": 0})
        assert pixels()[:3] == bytes((0, 0, 255))
        print(f"OK feedback: conserva rojo en el azul ({red}, {green}, {blue}) y se limpia con blackout")

        if args.measure:
            medir(r, store, draw, args.measure)


def medir(renderer, store, draw, count):
    store.update({"hue": .5})
    keys = [k for k, _ in EFFECTS]
    print(f"640×360 · mediana de {count} fotogramas con glFinish")
    for case in ((), *((name,) for name in keys), tuple(keys)):
        store.update({name: float(name in case) for name in keys})
        for _ in range(5):
            draw()
            renderer._gl.glFinish()
        samples = []
        for _ in range(count):
            start = time.perf_counter()
            draw()
            renderer._gl.glFinish()
            samples.append((time.perf_counter() - start) * 1000)
        print(f"{', '.join(case) if case else 'apagados'}: {statistics.median(samples):.2f} ms")


if __name__ == "__main__":
    main()
