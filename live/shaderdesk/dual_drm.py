"""Dos superficies de proyección SDL2/KMSDRM en un dispositivo DRM y contexto EGL."""
import os
import re
from contextlib import ExitStack
from ctypes import CDLL, POINTER, Structure, byref, c_char_p, c_int, c_uint, c_void_p
from ctypes.util import find_library
from functools import partial
from time import perf_counter, sleep

from decks import crear_fbo
from mesa import dimensions

_VIDEO = 0x20
_OPENGL = 0x02
_FULLSCREEN = 0x01
_CENTERED = 0x2FFF0000
_GL_MAJOR, _GL_MINOR, _GL_PROFILE_MASK = 17, 18, 21
_GL_PROFILE_ES = 4
_OVERLAP = .10
_PROJECTION_SCALE = .67


class Mode(Structure):
    _fields_ = [("format", c_uint), ("w", c_int), ("h", c_int),
                ("refresh_rate", c_int), ("driverdata", c_void_p)]


def _sdl():
    path = find_library("SDL2-2.0") or find_library("SDL2")
    if path is None:
        raise RuntimeError("La salida doble requiere SDL2 con el controlador KMSDRM (libsdl2-2.0-0).")
    lib = CDLL(path)
    for name, result, args in (
        ("Init", c_int, [c_uint]),
        ("Quit", None, []),
        ("GetError", c_char_p, []),
        ("GetNumVideoDisplays", c_int, []),
        ("GetNumDisplayModes", c_int, [c_int]),
        ("GetDisplayMode", c_int, [c_int, c_int, POINTER(Mode)]),
        ("CreateWindow", c_void_p, [c_char_p, c_int, c_int, c_int, c_int, c_uint]),
        ("DestroyWindow", None, [c_void_p]),
        ("GetWindowDisplayIndex", c_int, [c_void_p]),
        ("SetWindowDisplayMode", c_int, [c_void_p, POINTER(Mode)]),
        ("SetWindowFullscreen", c_int, [c_void_p, c_uint]),
        ("ShowCursor", c_int, [c_int]),
        ("GL_SetAttribute", c_int, [c_int, c_int]),
        ("GL_CreateContext", c_void_p, [c_void_p]),
        ("GL_DeleteContext", None, [c_void_p]),
        ("GL_MakeCurrent", c_int, [c_void_p, c_void_p]),
        ("GL_GetDrawableSize", None, [c_void_p, POINTER(c_int), POINTER(c_int)]),
        ("GL_SetSwapInterval", c_int, [c_int]),
        ("GL_SwapWindow", None, [c_void_p]),
        ("PumpEvents", None, []),
        ("FlushEvents", None, [c_uint, c_uint]),
    ):
        fn = getattr(lib, "SDL_" + name)
        fn.restype, fn.argtypes = result, args
    return lib


def _error(lib, message):
    return RuntimeError(f"{message}: {lib.SDL_GetError().decode('utf-8', 'replace')}")


def _check(lib, result, message):
    if result < 0:
        raise _error(lib, message)


def _mode(lib, display, width, height, refresh):
    modes = lib.SDL_GetNumDisplayModes(display)
    _check(lib, modes, f"Modos de pantalla {display + 1}")
    for i in range(modes):
        mode = Mode()
        _check(lib, lib.SDL_GetDisplayMode(display, i, byref(mode)), "Leer modo SDL2")
        if (mode.w, mode.h, mode.refresh_rate) == (width, height, refresh):
            return mode
    raise RuntimeError(f"La pantalla {display + 1} no anuncia {width}x{height} a {refresh} Hz.")


def _window(lib, cleanup, index, mode):
    position = _CENTERED | index
    window = lib.SDL_CreateWindow(b"KuboShow", position, position, mode.w, mode.h, _OPENGL)
    if not window:
        raise _error(lib, f"Abrir ventana para la pantalla {index + 1}")
    cleanup.callback(lib.SDL_DestroyWindow, window)
    _check(lib, lib.SDL_SetWindowDisplayMode(window, byref(mode)), "Elegir modo HDMI")
    _check(lib, lib.SDL_SetWindowFullscreen(window, _FULLSCREEN), "Activar pantalla completa")
    if lib.SDL_GetWindowDisplayIndex(window) != index:
        raise RuntimeError(f"SDL no asignó la ventana a la pantalla {index + 1}.")
    return window


def _layout(store):
    # Equivalente a «Repartir en fila» con 10 % de solape sobre cada proyector.
    width = 1 / (2 - _OVERLAP)
    store.output({"action": "set", "index": 0, "patch": {
        "region": {"x": 0, "y": 0, "w": width, "h": 1},
        "blend": {"l": 0, "r": _OVERLAP, "t": 0, "b": 0},
    }})
    store.output({"action": "add", "output": {
        "name": "out1", "region": {"x": 1 - width, "y": 0, "w": width, "h": 1},
        "blend": {"l": _OVERLAP, "r": 0, "t": 0, "b": 0},
    }})


def bind_target(gl, fbo, width, height):
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glViewport(0, 0, width, height)


def blit_output(gl, source, target, projection_size, display_size):
    gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, source)
    gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, target)
    gl.glBlitFramebuffer(0, 0, *projection_size, 0, 0, *display_size,
                         gl.GL_COLOR_BUFFER_BIT, gl.GL_LINEAR)
    gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, target)


def run(store, args, *, screen_count=2):
    from renderer import Renderer

    width, height = dimensions(args.mode)
    refresh = args.refresh or 60
    if refresh < 1:
        raise ValueError("La frecuencia HDMI debe ser positiva.")
    os.environ["SDL_VIDEODRIVER"] = "kmsdrm"
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    if args.device:
        match = re.fullmatch(r"card(\d+)", args.device.resolve().name)
        if match is None:
            raise ValueError("--device debe apuntar a una tarjeta DRM (/dev/dri/cardN).")
        os.environ["SDL_KMSDRM_DEVICE_INDEX"] = match[1]

    lib = _sdl()
    with ExitStack() as cleanup:
        _check(lib, lib.SDL_Init(_VIDEO), "Inicializar SDL2/KMSDRM")
        cleanup.callback(lib.SDL_Quit)
        displays = lib.SDL_GetNumVideoDisplays()
        if displays < screen_count:
            raise RuntimeError(f"Se necesitan {screen_count} pantallas HDMI activas en la misma tarjeta. SDL detectó {displays}.")
        for key, value in ((_GL_PROFILE_MASK, _GL_PROFILE_ES), (_GL_MAJOR, 3), (_GL_MINOR, 0)):
            _check(lib, lib.SDL_GL_SetAttribute(key, value), "Solicitar OpenGL ES 3")
        modes = [_mode(lib, i, width, height, refresh) for i in range(screen_count)]
        windows = [_window(lib, cleanup, i, mode) for i, mode in enumerate(modes)]
        context = lib.SDL_GL_CreateContext(windows[0])
        if not context:
            raise _error(lib, "Crear contexto EGL compartido")
        cleanup.callback(lib.SDL_GL_DeleteContext, context)
        _check(lib, lib.SDL_GL_SetSwapInterval(1), "Activar sincronía vertical")
        lib.SDL_ShowCursor(0)

        def select(window):
            _check(lib, lib.SDL_GL_MakeCurrent(window, context), "Seleccionar superficie EGL")

        for window in windows:
            select(window)
            w, h = c_int(), c_int()
            lib.SDL_GL_GetDrawableSize(window, byref(w), byref(h))
            if (w.value, h.value) != (width, height):
                raise RuntimeError(f"SDL abrió {w.value}x{h.value}, se pidió {width}x{height}.")

        select(windows[0])
        if screen_count == 2 and len(store.snapshot()["outputs"]) == 1:
            _layout(store)
            store.quality({"mode": "manual", "scale": .5})
        render = Renderer("SDL2/KMSDRM", store, args.shader)
        gl = render._ensure_gl()
        canvas = (round(width * (2 - _OVERLAP)), height) if screen_count == 2 else (width, height)
        scale = (getattr(args, "projection_scale", None) or _PROJECTION_SCALE) if screen_count == 2 else 1
        projection = (max(1, round(width * scale)), max(1, round(height * scale)))
        display = (width, height)
        if projection != display:
            targets = [crear_fbo(gl, *projection)[0] for _ in windows]
            binds = [partial(bind_target, gl, fbo, *projection) for fbo in targets]
        else:
            targets = []
            binds = [partial(select, window) for window in windows]
        render.init(*projection, list(enumerate(binds)), canvas)
        start = perf_counter()
        frame = 0
        while not args.frames or frame < args.frames:
            lib.SDL_PumpEvents()
            lib.SDL_FlushEvents(0, 0xFFFF)
            frame_started = perf_counter()
            render.render(frame, frame_started - start)
            for index, window in enumerate(windows):
                select(window)
                if targets:
                    blit_output(gl, targets[index], 0, projection, display)
                lib.SDL_GL_SwapWindow(window)
            frame += 1
            sleep(max(0, 1 / refresh - (perf_counter() - frame_started)))
