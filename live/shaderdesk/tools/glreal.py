#!/usr/bin/env python3
"""Comprueba Shaderbang y PyOpenGL reales sobre un pbuffer Mesa, sin DRM."""
import argparse
import ctypes
import logging
import os
import sys
from pathlib import Path

os.environ.setdefault("EGL_PLATFORM", "surfaceless")
os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from OpenGL import EGL, GL
from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels
from shaderbang.input import _setup, _update

import decks
from renderer import Renderer
from show import Store

W, H = 640, 360


def abrir(desktop):
    display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
    EGL.eglInitialize(display, None, None)
    api = EGL.EGL_OPENGL_API if desktop else EGL.EGL_OPENGL_ES_API
    EGL.eglBindAPI(api)
    attribs = (EGL.EGLint * 11)(
        EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT,
        EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT if desktop else EGL.EGL_OPENGL_ES3_BIT,
        EGL.EGL_RED_SIZE, 8, EGL.EGL_GREEN_SIZE, 8, EGL.EGL_BLUE_SIZE, 8, EGL.EGL_NONE,
    )
    config, count = (EGL.EGLConfig * 1)(), EGL.EGLint()
    EGL.eglChooseConfig(display, attribs, config, 1, count)
    assert count.value == 1, "sin configuración EGL"
    surface = EGL.eglCreatePbufferSurface(display, config[0], (EGL.EGLint * 5)(
        EGL.EGL_WIDTH, W, EGL.EGL_HEIGHT, H, EGL.EGL_NONE,
    ))
    attrs = (EGL.EGLint * 1)(EGL.EGL_NONE) if desktop else (EGL.EGLint * 3)(
        EGL.EGL_CONTEXT_CLIENT_VERSION, 3, EGL.EGL_NONE,
    )
    context = EGL.eglCreateContext(display, config[0], EGL.EGL_NO_CONTEXT, attrs)
    EGL.eglMakeCurrent(display, surface, surface, context)
    return display, surface, context


class ErroresOpenGL(logging.Handler):
    def __init__(self):
        super().__init__()
        self.fallos = []

    def emit(self, record):
        if "Failure on gl" in record.getMessage():
            self.fallos.append(record.getMessage().splitlines()[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desktop", action="store_true", help="crea un contexto OpenGL de escritorio")
    args = parser.parse_args()
    display, surface, context = abrir(args.desktop)
    errores = ErroresOpenGL()
    logging.getLogger("OpenGL").addHandler(errores)
    try:
        print(GL.glGetString(GL.GL_VERSION).decode(), "/", GL.glGetString(GL.GL_RENDERER).decode())
        store = Store()
        renderer = Renderer("prueba", store, Path("neon.glsl"))
        assert _setup(W, H) == 0, "falló el callback de inicio"
        assert renderer._gl.__name__ == ("OpenGL.GL" if args.desktop else "OpenGL.GLES3")
        fbo, _ = decks.crear_fbo(renderer._gl, W, H)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        muestras = []
        for frame, (a, b, shader) in enumerate((
            ("neon", "grid", "neon"),
            ("object", "text", "neon"),
            ("neon", "texture", "eco_cromatico"),
            ("neon", "texture", "refraccion_circuitos"),
        )):
            store.set_shader(shader)
            store.update({"deckA": a, "deckB": b, "mix": .5, "text": "Mesa"})
            assert _update(2 * frame, float(frame)) == 0, "falló el callback de dibujo"
            assert _update(2 * frame + 1, frame + .5) == 0
            assert GL.glGetIntegerv(GL.GL_FRAMEBUFFER_BINDING) == fbo
            assert GL.glGetError() == GL.GL_NO_ERROR
            assert not store.state()["render"].get("error"), store.state()["render"]
            rgba = ctypes.create_string_buffer(W * H * 4)
            glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
            muestras.append(rgba.raw)
            assert max(rgba.raw[0::4]) > 20, (a, b, shader)
            print(f"  OK {a} + {b} ({shader})")
        assert len(set(muestras)) == len(muestras), "las composiciones deben producir imágenes distintas"
        store.update({"blackout": True})
        assert _update(2 * len(muestras), float(len(muestras))) == 0
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
        assert rgba.raw == b"\0\0\0\xff" * (W * H), "blackout no negro"
        assert not errores.fallos, errores.fallos
        print("  OK blackout y llamadas OpenGL")
    finally:
        logging.getLogger("OpenGL").removeHandler(errores)
        EGL.eglMakeCurrent(display, EGL.EGL_NO_SURFACE, EGL.EGL_NO_SURFACE, EGL.EGL_NO_CONTEXT)
        EGL.eglDestroySurface(display, surface)
        EGL.eglDestroyContext(display, context)
        EGL.eglTerminate(display)


if __name__ == "__main__":
    main()
