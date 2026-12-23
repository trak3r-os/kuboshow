"""Offscreen EGL context (Mesa) to try the desk on a PC."""
import os
import time
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def pbuffer(width, height, desktop=False):
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    os.environ.setdefault("EGL_PLATFORM", "surfaceless")
    from OpenGL import EGL

    display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
    EGL.eglInitialize(display, None, None)
    surface, context = EGL.EGL_NO_SURFACE, EGL.EGL_NO_CONTEXT
    try:
        api = EGL.EGL_OPENGL_API if desktop else EGL.EGL_OPENGL_ES_API
        EGL.eglBindAPI(api)
        attribs = (EGL.EGLint * 11)(
            EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT,
            EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT if desktop else EGL.EGL_OPENGL_ES3_BIT,
            EGL.EGL_RED_SIZE, 8, EGL.EGL_GREEN_SIZE, 8, EGL.EGL_BLUE_SIZE, 8, EGL.EGL_NONE,
        )
        config, count = (EGL.EGLConfig * 1)(), EGL.EGLint()
        EGL.eglChooseConfig(display, attribs, config, 1, count)
        if count.value != 1:
            raise RuntimeError("No EGL configuration for requested mode")
        surface = EGL.eglCreatePbufferSurface(display, config[0], (EGL.EGLint * 5)(
            EGL.EGL_WIDTH, width, EGL.EGL_HEIGHT, height, EGL.EGL_NONE,
        ))
        attrs = (EGL.EGLint * 1)(EGL.EGL_NONE) if desktop else (EGL.EGLint * 3)(
            EGL.EGL_CONTEXT_CLIENT_VERSION, 3, EGL.EGL_NONE,
        )
        context = EGL.eglCreateContext(display, config[0], EGL.EGL_NO_CONTEXT, attrs)
        EGL.eglMakeCurrent(display, surface, surface, context)
        yield
    finally:
        EGL.eglMakeCurrent(display, EGL.EGL_NO_SURFACE, EGL.EGL_NO_SURFACE, EGL.EGL_NO_CONTEXT)
        if surface:
            EGL.eglDestroySurface(display, surface)
        if context:
            EGL.eglDestroyContext(display, context)
        EGL.eglTerminate(display)


def dimensions(mode):
    try:
        width, height = map(int, mode.lower().split("x"))
    except ValueError:
        raise ValueError("The mode must have the format WIDTHxHEIGHT") from None
    if width < 1 or height < 1:
        raise ValueError("Width and height must be positive")
    return width, height


def run(store, args):
    from renderer import Renderer

    width, height = dimensions(args.mode)
    limit = args.frames or 0
    refresh = 25 if args.refresh is None else args.refresh
    if refresh <= 0 or limit < 0:
        raise ValueError("The frequency must be positive and the frames, non-negative")
    with pbuffer(width, height):
        renderer = Renderer("mesa", store, Path(args.shader), output_index=args.output, rehearse=True)
        renderer.init(width, height)
        frame = 0
        origin = time.monotonic()
        while (not limit or frame < limit) and not getattr(args, "stop_requested", False):
            started = time.monotonic()
            renderer.render(frame, started - origin)
            renderer._gl.glFinish()
            frame += 1
            left = started + 1 / refresh - time.monotonic()
            if left > 0 and (not limit or frame < limit):
                time.sleep(left)
