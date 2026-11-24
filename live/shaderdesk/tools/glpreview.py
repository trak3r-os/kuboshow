#!/usr/bin/env python3
"""Pixels and cost of the output monitor over real Mesa and PyOpenGL."""
import io
import statistics
import time
from pathlib import Path

from PIL import Image

from glreal import GL, H, W
from mesa import pbuffer
from decks import crear_fbo
from preview_gl import PreviewCapture
from renderer import Renderer
from show import Store


def entero(pname):
    return int(GL.glGetIntegerv(pname))


def validar_lectura(gl):
    draw, tex = crear_fbo(gl, W, H)
    read, _ = crear_fbo(gl, W, H)
    gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, draw)
    gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, read)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
    gl.glClearColor(0, 0, 1, 1)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)
    gl.glEnable(gl.GL_SCISSOR_TEST)
    gl.glScissor(0, H // 2, W, H // 2)
    gl.glClearColor(1, 0, 0, 1)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)
    gl.glDisable(gl.GL_SCISSOR_TEST)
    captura = PreviewCapture(gl)
    try:
        for _ in range(2):
            w, h, data = captura.read(W, H)
            assert (w, h) == (320, 180)
            assert data[:4] == b"\x00\x00\xff\xff"
            assert data[-4:] == b"\xff\x00\x00\xff"
            assert entero(GL.GL_READ_FRAMEBUFFER_BINDING) == read
            assert entero(GL.GL_DRAW_FRAMEBUFFER_BINDING) == draw
            assert entero(GL.GL_TEXTURE_BINDING_2D) == tex
        print("OK reduction, origin and restoration of framebuffer and texture")
    finally:
        captura.release()
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)


def medir(renderer, monitor, gl):
    def lote(enabled, frame):
        monitor.set_enabled(enabled)
        times = []
        for n in range(frame, frame + 75):
            started = time.perf_counter()
            renderer.render(n, n / 25)
            gl.glFinish()
            times.append((time.perf_counter() - started) * 1000)
        return times

    capturas = []
    original = renderer._read_preview

    def timed_read():
        before = time.perf_counter()
        result = original()
        capturas.append((time.perf_counter() - before) * 1000)
        return result

    renderer._read_preview = timed_read
    lote(False, 0)
    assert not capturas and renderer._preview_capture is None
    sin = lote(False, 75)
    con = lote(True, 150)
    end = time.monotonic() + 2
    while not monitor.jpeg() and time.monotonic() < end:
        time.sleep(.005)
    with Image.open(io.BytesIO(monitor.jpeg())) as image:
        assert image.size == (320, 180)
    print(f"640×360, 75 frames per batch. Median without/with monitor: "
          f"{statistics.median(sin):.2f}/{statistics.median(con):.2f} ms")
    print(f"{len(capturas)} lecturas. Mediana/P95: "
          f"{statistics.median(capturas):.2f}/{statistics.quantiles(capturas, n=20)[18]:.2f} ms")


def main():
    with pbuffer(W, H):
        comprobar()


def comprobar():
    store = Store()
    try:
        r = Renderer("prueba", store, Path("neon.glsl"))
        r.init(W, H)
        validar_lectura(r._gl)
        medir(r, store.preview, r._gl)
    finally:
        store.preview.close()


if __name__ == "__main__":
    main()
