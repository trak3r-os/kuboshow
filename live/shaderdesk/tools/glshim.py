"""PyOpenGL shim over libGLESv2 (Mesa) via ctypes, plus an EGL pbuffer context.

Used to run the Renderer and REAL decks on the development PC, where PyOpenGL and
shaderbang are not installed. Mimics the PyOpenGL signatures used by renderer.py and
decks.py (glGenTextures(1) -> int, glShaderSource(sh, str), glGetShaderInfoLog -> bytes...).

Usage:
    import glshim
    gl = glshim.abrir(640, 360)          # EGL ES 3.0 context with pbuffer 640x360
    glshim.instalar_shaderbang()         # fake shaderbang modules (before importing renderer)
    import renderer
    r = renderer.Renderer("t", store, Path("x"), output_index=0)
    r._gl = gl; r.init(640, 360); r.render(frame, tiempo)
    img = glshim.leer(gl)                # PIL.Image RGB of the last drawn on screen
"""
import ctypes as C
import os
import sys
import types

_CONSTANTES = dict(
    GL_VERTEX_SHADER=0x8B31, GL_FRAGMENT_SHADER=0x8B30, GL_COMPILE_STATUS=0x8B81,
    GL_LINK_STATUS=0x8B82, GL_INFO_LOG_LENGTH=0x8B84,
    GL_TEXTURE_2D=0xDE1, GL_R8=0x8229, GL_RED=0x1903, GL_RGBA=0x1908, GL_RGB=0x1907,
    GL_RGBA8=0x8058, GL_UNSIGNED_BYTE=0x1401,
    GL_TEXTURE_MAG_FILTER=0x2800, GL_TEXTURE_MIN_FILTER=0x2801,
    GL_TEXTURE_WRAP_S=0x2802, GL_TEXTURE_WRAP_T=0x2803,
    GL_NEAREST=0x2600, GL_LINEAR=0x2601, GL_CLAMP_TO_EDGE=0x812F,
    GL_TEXTURE0=0x84C0, GL_TEXTURE1=0x84C1, GL_TEXTURE2=0x84C2, GL_TEXTURE3=0x84C3,
    GL_TRIANGLES=4,
    GL_FRAMEBUFFER=0x8D40, GL_READ_FRAMEBUFFER=0x8CA8, GL_DRAW_FRAMEBUFFER=0x8CA9,
    GL_COLOR_ATTACHMENT0=0x8CE0, GL_FRAMEBUFFER_COMPLETE=0x8CD5, GL_FRAMEBUFFER_BINDING=0x8CA6, GL_READ_FRAMEBUFFER_BINDING=0x8CAA, GL_TEXTURE_BINDING_2D=0x8069,
    GL_VIEWPORT=0xBA2, GL_BLEND=0xBE2, GL_SRC_ALPHA=0x302, GL_ONE_MINUS_SRC_ALPHA=0x303,
    GL_COLOR_BUFFER_BIT=0x4000, GL_PACK_ALIGNMENT=0xD05, GL_UNPACK_ALIGNMENT=0xCF5,
    GL_NO_ERROR=0,
    GL_RGBA16F=0x881A, GL_RGBA32F=0x8814, GL_HALF_FLOAT=0x140B, GL_FLOAT=0x1406, GL_REPEAT=0x2901,
    GL_LINEAR_MIPMAP_LINEAR=0x2703, GL_TEXTURE_WRAP_R=0x8072,
    GL_TEXTURE_CUBE_MAP=0x8513, GL_TEXTURE_CUBE_MAP_POSITIVE_X=0x8515,
    GL_TEXTURE4=0x84C4, GL_TEXTURE5=0x84C5,
    GL_RG16F=0x822F, GL_RG=0x8227, GL_CURRENT_PROGRAM=0x8B8D, GL_VERTEX_ARRAY_BINDING=0x85B5,
    GL_ACTIVE_TEXTURE=0x84E0,
)


class Shim:
    """Funciones GLES con firma estilo PyOpenGL."""

    def __init__(self):
        self.g = g = C.CDLL("libGLESv2.so.2")
        for k, v in _CONSTANTES.items():
            setattr(self, k, v)
        g.glCreateShader.restype = C.c_uint
        g.glCreateProgram.restype = C.c_uint
        g.glCheckFramebufferStatus.restype = C.c_uint
        g.glGetError.restype = C.c_uint
        g.glGetUniformLocation.restype = C.c_int
        g.glGetUniformLocation.argtypes = [C.c_uint, C.c_char_p]
        g.glUniform1f.argtypes = [C.c_int, C.c_float]
        g.glUniform2f.argtypes = [C.c_int] + [C.c_float] * 2
        g.glUniform3f.argtypes = [C.c_int] + [C.c_float] * 3
        g.glUniform4f.argtypes = [C.c_int] + [C.c_float] * 4
        g.glUniform1i.argtypes = [C.c_int, C.c_int]
        g.glUniform2i.argtypes = [C.c_int, C.c_int, C.c_int]
        g.glUniform2fv.argtypes = [C.c_int, C.c_int, C.POINTER(C.c_float)]
        g.glClearColor.argtypes = [C.c_float] * 4
        self.llamadas = []          # optional logging (glDrawArrays...) for testing

    # --- shaders and programs ---
    def glCreateShader(self, tipo):
        return int(self.g.glCreateShader(tipo))

    def glShaderSource(self, sh, fuente):
        b = C.c_char_p(fuente.encode())
        self.g.glShaderSource(sh, 1, C.byref(b), None)

    def glCompileShader(self, sh):
        self.g.glCompileShader(sh)

    def glGetShaderiv(self, sh, pname):
        v = C.c_int()
        self.g.glGetShaderiv(sh, pname, C.byref(v))
        return v.value

    def glGetShaderInfoLog(self, sh):
        n = self.glGetShaderiv(sh, self.GL_INFO_LOG_LENGTH)
        buf = C.create_string_buffer(max(n, 1))
        self.g.glGetShaderInfoLog(sh, n, None, buf)
        return buf.value

    def glDeleteShader(self, sh):
        self.g.glDeleteShader(sh)

    def glCreateProgram(self):
        return int(self.g.glCreateProgram())

    def glAttachShader(self, p, sh):
        self.g.glAttachShader(p, sh)

    def glLinkProgram(self, p):
        self.g.glLinkProgram(p)

    def glGetProgramiv(self, p, pname):
        v = C.c_int()
        self.g.glGetProgramiv(p, pname, C.byref(v))
        return v.value

    def glGetProgramInfoLog(self, p):
        n = self.glGetProgramiv(p, self.GL_INFO_LOG_LENGTH)
        buf = C.create_string_buffer(max(n, 1))
        self.g.glGetProgramInfoLog(p, n, None, buf)
        return buf.value

    def glDeleteProgram(self, p):
        self.g.glDeleteProgram(p)

    def glUseProgram(self, p):
        self.g.glUseProgram(p)

    def glGetUniformLocation(self, p, nombre):
        return self.g.glGetUniformLocation(p, nombre.encode())

    def glUniform1f(self, loc, a):
        self.g.glUniform1f(loc, a)

    def glUniform1i(self, loc, a):
        self.g.glUniform1i(loc, a)

    def glUniform2f(self, loc, a, b):
        self.g.glUniform2f(loc, a, b)

    def glUniform2i(self, loc, a, b):
        self.g.glUniform2i(loc, a, b)

    def glUniform2fv(self, loc, cuenta, valores):
        """Vector of `cuenta` vec2; `valores` is a flat sequence of 2*count floats."""
        arr = (C.c_float * len(valores))(*valores)
        self.g.glUniform2fv(loc, cuenta, arr)

    def glUniform3f(self, loc, a, b, c):
        self.g.glUniform3f(loc, a, b, c)

    def glUniform4f(self, loc, a, b, c, d):
        self.g.glUniform4f(loc, a, b, c, d)

    # --- texturas ---
    def glGenTextures(self, n):
        v = C.c_uint()
        self.g.glGenTextures(1, C.byref(v))
        return v.value

    def glBindTexture(self, target, tex):
        self.g.glBindTexture(target, tex)

    def glTexImage2D(self, target, nivel, fmt_interno, w, h, borde, fmt, tipo, datos):
        self.g.glTexImage2D(target, nivel, fmt_interno, w, h, borde, fmt, tipo, datos)

    def glTexSubImage2D(self, target, nivel, x, y, w, h, fmt, tipo, datos):
        # Match PyOpenGL's contiguous NumPy buffer support without copying.
        pixels = C.c_void_p(datos.ctypes.data) if hasattr(datos, "ctypes") else datos
        self.g.glTexSubImage2D(target, nivel, x, y, w, h, fmt, tipo, pixels)

    def glTexParameteri(self, target, pname, v):
        self.g.glTexParameteri(target, pname, v)

    def glDeleteTextures(self, *args):
        lista = args[-1]
        arr = (C.c_uint * len(lista))(*lista)
        self.g.glDeleteTextures(len(lista), arr)

    def glActiveTexture(self, unidad):
        self.g.glActiveTexture(unidad)

    def glGenerateMipmap(self, target):
        self.g.glGenerateMipmap(target)

    def glCopyTexSubImage2D(self, target, nivel, xo, yo, x, y, w, h):
        self.g.glCopyTexSubImage2D(target, nivel, xo, yo, x, y, w, h)

    # --- framebuffers ---
    def glGenFramebuffers(self, n):
        v = C.c_uint()
        self.g.glGenFramebuffers(1, C.byref(v))
        return v.value

    def glBindFramebuffer(self, target, fbo):
        self.g.glBindFramebuffer(target, fbo)

    def glFramebufferTexture2D(self, target, attach, textarget, tex, nivel):
        self.g.glFramebufferTexture2D(target, attach, textarget, tex, nivel)

    def glCheckFramebufferStatus(self, target):
        return int(self.g.glCheckFramebufferStatus(target))

    def glDeleteFramebuffers(self, *args):
        lista = args[-1]
        arr = (C.c_uint * len(lista))(*lista)
        self.g.glDeleteFramebuffers(len(lista), arr)

    # --- state and drawing ---
    def glGetIntegerv(self, pname):
        if pname == self.GL_VIEWPORT:
            v = (C.c_int * 4)()
            self.g.glGetIntegerv(pname, v)
            return list(v)
        v = C.c_int()
        self.g.glGetIntegerv(pname, C.byref(v))
        return v.value

    def glViewport(self, x, y, w, h):
        self.g.glViewport(x, y, w, h)

    def glEnable(self, cap):
        self.g.glEnable(cap)

    def glDisable(self, cap):
        self.g.glDisable(cap)

    def glBlendFunc(self, a, b):
        self.g.glBlendFunc(a, b)

    def glClearColor(self, r, g, b, a):
        self.g.glClearColor(r, g, b, a)

    def glClear(self, mascara):
        self.g.glClear(mascara)

    def glGenVertexArrays(self, n):
        v = C.c_uint()
        self.g.glGenVertexArrays(1, C.byref(v))
        return v.value

    def glBindVertexArray(self, vao):
        self.g.glBindVertexArray(vao)

    def glDrawArrays(self, modo, primero, n):
        self.g.glDrawArrays(modo, primero, n)
        self.llamadas.append("draw")

    def glGetError(self):
        return int(self.g.glGetError())

    def glFinish(self):
        self.g.glFinish()

    def glReadPixels(self, x, y, w, h, fmt, tipo):
        self.g.glPixelStorei(self.GL_PACK_ALIGNMENT, 1)
        buf = (C.c_ubyte * (w * h * 4))()
        self.g.glReadPixels(x, y, w, h, fmt, tipo, buf)
        return bytes(buf)


def abrir(ancho, alto):
    """Creates an EGL ES 3.0 context with a width x height pbuffer and returns the Shim (already active)."""
    egl = C.CDLL("libEGL.so.1")
    for f in ("eglGetDisplay", "eglCreateContext", "eglCreatePbufferSurface"):
        getattr(egl, f).restype = C.c_void_p
    egl.eglInitialize.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p]
    egl.eglChooseConfig.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_int, C.c_void_p]
    egl.eglCreateContext.argtypes = [C.c_void_p] * 4
    egl.eglCreatePbufferSurface.argtypes = [C.c_void_p] * 3
    egl.eglMakeCurrent.argtypes = [C.c_void_p] * 4
    dpy = egl.eglGetDisplay(None)
    mj, mn = C.c_int(), C.c_int()
    assert egl.eglInitialize(dpy, C.byref(mj), C.byref(mn)), "eglInitialize"
    egl.eglBindAPI(0x30A0)
    cfgattr = (C.c_int * 13)(
        0x3033, 1, 0x3040, 0x40,                       # pbuffer + ES3
        0x3024, 8, 0x3023, 8, 0x3022, 8, 0x3021, 8,   # RGBA8 to measure pixels
        0x3038,
    )
    cfg, n = C.c_void_p(), C.c_int()
    egl.eglChooseConfig(dpy, cfgattr, C.byref(cfg), 1, C.byref(n))
    assert n.value, "no EGL config"
    ctx = egl.eglCreateContext(dpy, cfg, None, (C.c_int * 3)(0x3098, 3, 0x3038))
    surf = egl.eglCreatePbufferSurface(dpy, cfg, (C.c_int * 6)(0x3057, ancho, 0x3056, alto, 0x3038, 0))
    assert egl.eglMakeCurrent(dpy, surf, surf, ctx), "eglMakeCurrent"
    gl = Shim()
    gl.ancho, gl.alto = ancho, alto
    gl._egl = (egl, dpy, ctx, surf)          # prevents the GC from closing the context
    gl.g.glGetString.restype = C.c_char_p
    gl.descripcion = "%s / %s" % (gl.g.glGetString(0x1F02).decode(), gl.g.glGetString(0x1F01).decode())
    return gl


def instalar_shaderbang():
    """Logs fake shaderbang modules to be able to import renderer.py without the real library."""
    if "shaderbang" in sys.modules:
        return
    sb = types.ModuleType("shaderbang")
    sbl = types.ModuleType("shaderbang.lib")
    sbi = types.ModuleType("shaderbang.input")

    class Input:
        def __init__(self, *a, **k):
            pass

    sbi.Input = Input
    sb.lib, sb.input = sbl, sbi
    sys.modules.update({"shaderbang": sb, "shaderbang.lib": sbl, "shaderbang.input": sbi})


def leer(gl):
    """Reads the default framebuffer (screen) as a PIL RGB image, with and towards the bottom."""
    from PIL import Image
    gl.g.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    datos = gl.glReadPixels(0, 0, gl.ancho, gl.alto, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
    img = Image.frombytes("RGBA", (gl.ancho, gl.alto), datos).transpose(Image.FLIP_TOP_BOTTOM)
    return img.convert("RGB")


def crear_renderer(gl, store, indice_salida=0, modulo=None, preparar=None):
    """Instantiates a Renderer (the current one or the `modulo` specified) over the shim and starts it.
    `preparar(r)` is called just before init (e.g. to patch the loading of shaders from
    the old renderer)."""
    from pathlib import Path
    instalar_shaderbang()
    if modulo is None:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import renderer as modulo
    r = modulo.Renderer("prueba", store, Path("x"), output_index=indice_salida)
    r._gl = gl
    if preparar is not None:
        preparar(r)
    r.init(gl.ancho, gl.alto)
    return r


def cargar_modulo_antiguo(carpeta, nombre="renderer_antes"):
    """Import `renderer.py` from another folder (the backup before the change) with a
    different name, to compare the before and after in the same process."""
    import importlib.util
    instalar_shaderbang()
    ruta = os.path.join(carpeta, "renderer.py")
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo
