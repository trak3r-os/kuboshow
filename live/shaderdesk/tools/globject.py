#!/usr/bin/env python3
"""Numeric verifications of the 3D objects layer (decks_object.py) with REAL GLES (Mesa/EGL).

Usage (from live/shaderdesk):
    python3 tools/globject.py [--salida DIR] [--solo a,b,c,d,e,f,g,h,i]

  a  the 7 models from assets/models appear (coverage > 0), centered, without GL error; the source
     leaves FBO, VAO, viewport and depth as it found them; one draw call per object.
  b  rotY rotates the object, scale enlarges it (proportionally), posX/posY moves it on screen,
     rotZ rolls it.
  c  auto rotation (spin): advances with the clock, manual rotation IS ADDED, does not depend on the
     speed, two renders at the same time are identical (decks A and B share source).
  d  pulse: immediate scale hit and fall.
  e  materials: the five change the average color, hue has only hologram/chrome, light and level
     change the shading.
  f  transparent background: rgba = 0 outside the object, premultiplied color, soft edges with MSAA.
  g  the object over a shader (neon) with the complete Renderer at mix .5 (normal/add/screen)
     matches the mix formula and is visible; audio.bass -> scale by the Store reaches the render.
  h  the reusable 3D layer (Scene3D): own meshes, depth with several objects, 32-bit indices
     (more than 65535 vertices), LRU cache frees buffers, fallback without MSAA.
  i  performance information (OBJ analysis and frames in Mesa; NOT valid for the Pi).

Exits with code 0 if everything passes. Images are saved in --salida."""
import argparse
import ctypes as C
import math
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402
from PIL import Image                   # noqa: E402

import glshim                           # noqa: E402

W, H = 640, 360
SALIDA = tempfile.gettempdir()
fallos = []

_NUEVAS = dict(
    GL_ARRAY_BUFFER=0x8892, GL_ELEMENT_ARRAY_BUFFER=0x8893, GL_STATIC_DRAW=0x88E4,
    GL_UNSIGNED_SHORT=0x1403, GL_UNSIGNED_INT=0x1405, GL_FALSE=0, GL_TRUE=1,
    GL_DEPTH_TEST=0xB71, GL_DEPTH_BUFFER_BIT=0x100, GL_DEPTH_COMPONENT16=0x81A5,
    GL_RENDERBUFFER=0x8D41, GL_DEPTH_ATTACHMENT=0x8D00, GL_CULL_FACE=0xB44,
    GL_VERTEX_ARRAY_BINDING=0x85B5, GL_MAX_SAMPLES=0x8D57, GL_LESS=0x201,
    GL_RENDERBUFFER_BINDING=0x8CA7, GL_TEXTURE_BINDING_2D=0x8069,
)


def informar(ok, texto):
    print(("  OK    " if ok else "  FALLO ") + texto)
    if not ok:
        fallos.append(texto)


# ---------------------------------------------------------------------------------------
# Extended shim: buffers, renderbuffers, blit, matrices, and glDrawElements
# ---------------------------------------------------------------------------------------
def _direccion(datos):
    """Memory address of a ctypes array, bytes, or None (for void* parameters)."""
    if datos is None:
        return None
    if isinstance(datos, (bytes, bytearray)):
        return C.cast(C.c_char_p(bytes(datos)), C.c_void_p).value
    return C.addressof(datos)


class ShimObj(glshim.Shim):
    """glshim.Shim plus what the object layer needs, with PyOpenGL-style signatures."""

    def __init__(self):
        super().__init__()
        for k, v in _NUEVAS.items():
            setattr(self, k, v)
        g = self.g
        g.glBufferData.argtypes = [C.c_uint, C.c_ssize_t, C.c_void_p, C.c_uint]
        g.glVertexAttribPointer.argtypes = [C.c_uint, C.c_int, C.c_uint, C.c_ubyte, C.c_int, C.c_void_p]
        g.glDrawElements.argtypes = [C.c_uint, C.c_int, C.c_uint, C.c_void_p]
        g.glUniformMatrix4fv.argtypes = [C.c_int, C.c_int, C.c_ubyte, C.c_void_p]
        g.glUniformMatrix3fv.argtypes = [C.c_int, C.c_int, C.c_ubyte, C.c_void_p]
        g.glBlitFramebuffer.argtypes = [C.c_int] * 8 + [C.c_uint, C.c_uint]
        g.glIsEnabled.restype = C.c_ubyte
        g.glDepthMask.argtypes = [C.c_ubyte]
        g.glColorMask.argtypes = [C.c_ubyte] * 4
        g.glPolygonOffset.argtypes = [C.c_float, C.c_float]
        self.borrados = {"buffers": 0, "vaos": 0}

    def _generar(self, nombre):
        v = C.c_uint()
        getattr(self.g, nombre)(1, C.byref(v))
        return v.value

    def _borrar_lista(self, nombre, lista):
        lista = list(lista)
        arr = (C.c_uint * len(lista))(*lista)
        getattr(self.g, nombre)(len(lista), arr)

    # --- buffers and VAO ---
    def glGenBuffers(self, n):
        return self._generar("glGenBuffers")

    def glBindBuffer(self, target, buf):
        self.g.glBindBuffer(target, buf)

    def glBufferData(self, target, size, datos, uso):
        self.g.glBufferData(target, int(size), _direccion(datos), uso)

    def glDeleteBuffers(self, *args):
        self.borrados["buffers"] += len(args[-1])
        self._borrar_lista("glDeleteBuffers", args[-1])

    def glDeleteVertexArrays(self, *args):
        self.borrados["vaos"] += len(args[-1])
        self._borrar_lista("glDeleteVertexArrays", args[-1])

    def glEnableVertexAttribArray(self, i):
        self.g.glEnableVertexAttribArray(i)

    def glVertexAttribPointer(self, idx, tam, tipo, normalizar, paso, puntero):
        self.g.glVertexAttribPointer(idx, tam, tipo, normalizar, paso, puntero)

    def glDrawElements(self, modo, n, tipo, indices):
        self.llamadas.append("elementos")
        self.g.glDrawElements(modo, n, tipo, indices)

    # --- uniformes ---
    def glUniformMatrix4fv(self, loc, n, transponer, valor):
        self.g.glUniformMatrix4fv(loc, n, transponer, _direccion(valor))

    def glUniformMatrix3fv(self, loc, n, transponer, valor):
        self.g.glUniformMatrix3fv(loc, n, transponer, _direccion(valor))

    # --- renderbuffers, depth and blit ---
    def glGenRenderbuffers(self, n):
        return self._generar("glGenRenderbuffers")

    def glBindRenderbuffer(self, target, rb):
        self.g.glBindRenderbuffer(target, rb)

    def glRenderbufferStorage(self, target, fmt, w, h):
        self.g.glRenderbufferStorage(target, fmt, w, h)

    def glRenderbufferStorageMultisample(self, target, n, fmt, w, h):
        self.g.glRenderbufferStorageMultisample(target, n, fmt, w, h)

    def glFramebufferRenderbuffer(self, target, attach, rbtarget, rb):
        self.g.glFramebufferRenderbuffer(target, attach, rbtarget, rb)

    def glDeleteRenderbuffers(self, *args):
        self._borrar_lista("glDeleteRenderbuffers", args[-1])

    def glBlitFramebuffer(self, sx0, sy0, sx1, sy1, dx0, dy0, dx1, dy1, mascara, filtro):
        self.g.glBlitFramebuffer(sx0, sy0, sx1, sy1, dx0, dy0, dx1, dy1, mascara, filtro)

    def glDepthMask(self, v):
        self.g.glDepthMask(1 if v else 0)

    def glColorMask(self, r, g, b, a):
        self.g.glColorMask(1 if r else 0, 1 if g else 0, 1 if b else 0, 1 if a else 0)

    def glPolygonOffset(self, factor, unidades):
        self.g.glPolygonOffset(C.c_float(factor), C.c_float(unidades))

    def glDepthFunc(self, f):
        self.g.glDepthFunc(f)

    def glPixelStorei(self, pname, v):
        self.g.glPixelStorei(pname, v)

    def glIsEnabled(self, cap):
        return bool(self.g.glIsEnabled(cap))


class ShimSinMSAA(ShimObj):
    """Like a driver without multisample renderbuffers: the scene must fall to no MSAA on its own."""

    def glRenderbufferStorageMultisample(self, *a):
        raise RuntimeError("no multisampling (simulated)")


def abrir(clase=ShimObj):
    anterior = glshim.Shim
    glshim.Shim = clase
    try:
        return glshim.abrir(W, H)
    finally:
        glshim.Shim = anterior


# ---------------------------------------------------------------------------------------
# Image utilities
# ---------------------------------------------------------------------------------------
def leer_textura(gl, tex):
    """RGBA pixels (H, W, 4) uint8 of a texture, top to bottom, without touching the active FBO."""
    previo = gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING)
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex, 0)
    datos = gl.glReadPixels(0, 0, W, H, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, previo)
    gl.glDeleteFramebuffers([fbo])
    return np.frombuffer(datos, np.uint8).reshape(H, W, 4)[::-1].copy()


def sobre_fondo(rgba, fondo=(34, 38, 48)):
    """Premultiplied RGBA -> RGB over a solid background (to see it in a PNG)."""
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    rgb = rgba[..., :3].astype(np.float32) + (1.0 - a) * np.array(fondo, np.float32)
    return np.clip(rgb, 0, 255).astype(np.uint8)


def caja(rgba, umbral=16):
    """(x0, y0, x1, y1) of the pixels with alpha > threshold, or None."""
    ys, xs = np.nonzero(rgba[..., 3] > umbral)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def ancho_alto(c):
    return c[2] - c[0] + 1, c[3] - c[1] + 1


def centro(c):
    return (c[0] + c[2]) * 0.5, (c[1] + c[3]) * 0.5


def cobertura(rgba):
    return float((rgba[..., 3] > 16).mean())


def color_medio(rgba, umbral=250):
    """Average color (0..255) of the object's pixels (almost full alpha)."""
    m = rgba[..., 3] >= umbral
    if not m.any():
        return np.zeros(3)
    return rgba[..., :3][m].astype(np.float64).mean(axis=0)


def dif_media(a, b):
    return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())


def guardar(nombre, *imagenes):
    tiras = [np.clip(i, 0, 255).astype(np.uint8) for i in imagenes]
    partes = []
    for k, t in enumerate(tiras):
        if k:
            partes.append(np.full((t.shape[0], 6, 3), 70, np.uint8))
        partes.append(t)
    ruta = os.path.join(SALIDA, nombre)
    Image.fromarray(np.concatenate(partes, axis=1)).save(ruta)
    return ruta


def mosaico(nombre, imagenes, columnas):
    """Grid of HxWx3 images reduced by half."""
    pequenas = [np.asarray(Image.fromarray(i).resize((W // 2, H // 2), Image.LANCZOS)) for i in imagenes]
    while len(pequenas) % columnas:
        pequenas.append(np.zeros_like(pequenas[0]))
    filas = [np.concatenate(pequenas[k:k + columnas], axis=1) for k in range(0, len(pequenas), columnas)]
    ruta = os.path.join(SALIDA, nombre)
    Image.fromarray(np.concatenate(filas, axis=0)).save(ruta)
    return ruta


# ---------------------------------------------------------------------------------------
# Bank: the real "object" source with a Context like the one in decks.py
# ---------------------------------------------------------------------------------------
BASE = dict(model="torus", material="cian", rotX=0.0, rotY=0.0, rotZ=0.0, scale=1.0, posX=0.0, posY=0.0,
            spin=0.0, pulse=0.0, luz=35.0, hue=0.5, level=0.7, speed=1.0)


class Banco:
    def __init__(self, gl, muestras=None):
        import decks
        import decks_object
        self.gl, self.decks, self.mod = gl, decks, decks_object
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        self.fuente = decks_object.Objeto3D()
        if muestras is not None:
            self.fuente.fabricar_escena = lambda g, w, h: decks_object.Escena3D(g, w, h, muestras)
        self.fuente.init(gl, W, H)
        self.ctx = decks.Contexto(gl, W, H)
        self.ctx.fbo, self.ctx.tex = decks.crear_fbo(gl, W, H)
        self.n = 0
        self.t = 0.0
        self._soltar()

    def _soltar(self):
        """Leaves FBO 0 and VAO 0 linked, as a new Renderer finds them (other tests depend on this)."""
        self.gl.glBindFramebuffer(self.gl.GL_FRAMEBUFFER, 0)
        self.gl.glBindVertexArray(0)

    def pintar(self, t=None, **params):
        gl, ctx = self.gl, self.ctx
        self.t = self.t if t is None else t
        p = dict(BASE)
        p.update(params)
        self.n += 1
        ctx.tiempo = ctx.ahora = self.t
        ctx.frame = ctx.n = self.n
        ctx.params = p
        ctx.hue, ctx.level, ctx.speed = p["hue"], p["level"], p["speed"]
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, ctx.fbo)
        gl.glViewport(0, 0, W, H)
        gl.glBindVertexArray(self.vao)
        gl.llamadas.clear()
        tex = self.fuente.render(ctx)
        self.elementos = gl.llamadas.count("elementos")
        self.restaurado = (gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING) == ctx.fbo
                           and gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING) == self.vao
                           and list(gl.glGetIntegerv(gl.GL_VIEWPORT)) == [0, 0, W, H]
                           and not gl.glIsEnabled(gl.GL_DEPTH_TEST) and not gl.glIsEnabled(gl.GL_BLEND))
        if not isinstance(tex, int):
            raise AssertionError("render must return the scene texture id, not %r" % (tex,))
        img = leer_textura(gl, tex)
        self._soltar()
        return img

    def liberar(self):
        self.fuente.release()
        self._soltar()


MODELOS = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "models")) if f.endswith(".obj"))


# ---------------------------------------------------------------------------------------
# a) modelos
# ---------------------------------------------------------------------------------------
def prueba_a(gl):
    import decks_object
    print("\n[a] the %d models" % len(MODELOS))
    b = Banco(gl)
    informar(sorted(decks_object.modelos_disponibles()) == sorted(MODELOS),
             "modelos_disponibles() == expected OBJ: %s" % decks_object.modelos_disponibles())
    imgs = []
    for nombre in MODELOS:
        img = b.pintar(0.0, model=nombre, material="cian")
        c = caja(img)
        est = b.fuente.estado()
        if c is None:
            informar(False, "%-13s no aparece" % nombre)
            continue
        cx, cy = centro(c)
        w, h = ancho_alto(c)
        centrado = abs(cx - W / 2) <= 0.08 * W and abs(cy - H / 2) <= 0.08 * H
        informar(cobertura(img) > 0.015 and centrado and "error" not in est and est["modelo"] == nombre,
                 "%-13s cobertura %.1f%%, caja %dx%d centro (%.0f,%.0f), %d triangulos, muestras=%d"
                 % (nombre, 100 * cobertura(img), w, h, cx, cy, est["triangulos"], est["muestras"]))
        informar(b.elementos == 1, "%-13s a single draw call (%d)" % (nombre, b.elementos))
        informar(b.restaurado, "%-13s FBO, VAO, viewport, depth and blend restored" % nombre)
        imgs.append(sobre_fondo(img))
        guardar("modelo_%s.png" % nombre, imgs[-1])
    mosaico("modelos.png", imgs, 4)
    informar(gl.glGetError() == 0, "glGetError == 0")
    est = b.fuente.estado()
    b.pintar(0.0, model="no_existe")
    est2 = b.fuente.estado()
    informar("error" in est2 and est2["modelo"] == MODELOS[-1],
             "unknown model: continue with the previous one and notify (%s)" % est2.get("error"))
    b.pintar(0.0, model="../../etc/passwd")
    informar("error" in b.fuente.estado(), "model with path traversal rejected")
    informar(gl.glGetError() == 0, "glGetError == 0 after invalid models")
    b.liberar()


# ---------------------------------------------------------------------------------------
# b) transformaciones
# ---------------------------------------------------------------------------------------
def prueba_b(gl):
    print("\n[b] rotY, scale, posX/posY, rotZ")
    b = Banco(gl)
    base = b.pintar(0.0, model="trefoil_knot", material="cobre")
    gira = b.pintar(0.0, model="trefoil_knot", material="cobre", rotY=40.0)
    d = dif_media(base, gira)
    informar(d > 1.0, "rotY 0 -> 40 changes the image (avg. diff. %.2f)" % d)
    informar(dif_media(base, b.pintar(0.0, model="trefoil_knot", material="cobre")) < 0.01,
             "same parameters -> same image")
    inclina = b.pintar(0.0, model="trefoil_knot", material="cobre", rotX=50.0)
    informar(dif_media(base, inclina) > 1.0, "rotX 50 changes the image (%.2f)" % dif_media(base, inclina))
    guardar("b_rotaciones.png", sobre_fondo(base), sobre_fondo(gira), sobre_fondo(inclina))

    w0 = ancho_alto(caja(base))
    imgs = []
    for esc in (0.5, 1.0, 1.5, 2.0):
        img = b.pintar(0.0, model="icosphere", material="cobre", scale=esc)
        w, h = ancho_alto(caja(img))
        imgs.append(sobre_fondo(img))
        if esc == 1.0:
            w1 = w
        r = w / float(w1) if esc != 1.0 and "w1" in dir() else 1.0
    anchos = {}
    for esc in (0.5, 1.0, 1.5, 2.0):
        anchos[esc] = ancho_alto(caja(b.pintar(0.0, model="icosphere", material="cobre", scale=esc)))[0]
    for esc in (0.5, 1.5, 2.0):
        r = anchos[esc] / float(anchos[1.0])
        informar(abs(r - esc) <= 0.12 * esc, "scale %.1f: width %d px, %.2fx that of scale=1 (expected ~%.1f)"
                 % (esc, anchos[esc], r, esc))
    guardar("b_escala.png", *imgs[:3])
    cob = [cobertura(b.pintar(0.0, model="icosphere", scale=s)) for s in (1.0, 2.0)]
    informar(2.8 < cob[1] / cob[0] < 4.6, "coverage x%.2f when doubling scale (expected ~4)" % (cob[1] / cob[0]))

    ref = caja(b.pintar(0.0, model="icosphere", scale=0.4))
    cx0, cy0 = centro(ref)
    for px, py in ((0.5, 0.0), (-0.5, 0.0), (0.0, 0.5), (0.0, -0.5)):
        img = b.pintar(0.0, model="icosphere", scale=0.4, posX=px, posY=py)
        cx, cy = centro(caja(img))
        ex, ey = cx0 + px * W / 2.0, cy0 - py * H / 2.0
        informar(abs(cx - ex) <= 8 and abs(cy - ey) <= 8,
                 "posX=%+.1f posY=%+.1f: center (%.0f,%.0f), expected (%.0f,%.0f)" % (px, py, cx, cy, ex, ey))
    borde = b.pintar(0.0, model="icosphere", scale=0.5, posX=1.0, posY=-1.0)
    informar(cobertura(borde) > 0.0005, "posX=1 posY=-1 leaves the object in the visible corner (%.2f%%)"
             % (100 * cobertura(borde)))

    v = b.pintar(0.0, model="prism", rotZ=0.0)
    h2 = b.pintar(0.0, model="prism", rotZ=90.0)
    (wv, hv), (wh, hh) = ancho_alto(caja(v)), ancho_alto(caja(h2))
    informar(hv > wv and wh > hh, "rotZ 0 -> 90 flips the prism: %dx%d -> %dx%d" % (wv, hv, wh, hh))
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# c) giro automatico
# ---------------------------------------------------------------------------------------
def prueba_c(gl):
    print("\n[c] spin")
    b = Banco(gl)
    par = dict(model="trefoil_knot", material="cobre")
    quieto = b.pintar(0.0, spin=0.0, **par)
    quieto2 = b.pintar(5.0, spin=0.0, **par)
    informar(dif_media(quieto, quieto2) < 0.01, "spin=0: the object does not move with time")
    # spin=1 for 1 s in steps of 0.25 s (the dt limit is 0.25) = 36 degrees
    def estatico(rot_y):
        """Reference: the same pose with a new source and spin=0 (a source that has already spun keeps its angle)."""
        e = Banco(gl)
        img = e.pintar(1.0, spin=0.0, rotY=rot_y, **par)
        e.liberar()
        return img

    b = Banco(gl)
    b.pintar(0.0, spin=1.0, **par)
    for k in range(1, 5):
        auto = b.pintar(0.25 * k, spin=1.0, **par)
    estatico36 = estatico(36.0)
    informar(dif_media(auto, quieto) > 1.0, "spin=1 during 1 s changes the image (%.2f)" % dif_media(auto, quieto))
    d = dif_media(auto, estatico36)
    informar(d < 0.3, "spin=1 durante 1 s == rotY=36 estatico (dif. media %.3f)" % d)
    # the manual rotation IS ADDED to the automatic spin
    mas = b.pintar(1.0, spin=1.0, rotY=36.0, **par)
    est72 = estatico(72.0)
    informar(dif_media(mas, est72) < 0.3, "spin (36) + rotY=36 == rotY=72 (dif. media %.3f)" % dif_media(mas, est72))
    informar(dif_media(mas, estatico36) > 1.0, "the sum is distinguishable from just the spin (%.2f)" % dif_media(mas, estatico36))
    # two renders at the same time (decks A and B with the same source) are identical
    otra = b.pintar(1.0, spin=1.0, rotY=36.0, **par)
    informar(dif_media(mas, otra) < 0.01, "second render of the same identical frame (dt = 0)")
    # negative direction
    b2 = Banco(gl)
    b2.pintar(0.0, spin=-1.0, **par)
    for k in range(1, 5):
        neg = b2.pintar(0.25 * k, spin=-1.0, **par)
    est_neg = estatico(-36.0)
    informar(dif_media(neg, est_neg) < 0.3, "spin=-1 rotates in reverse (== rotY=-36, diff %.3f)" % dif_media(neg, est_neg))
    # a large clock jump does not give a whiplash: dt bounded to 0.25 s
    b3 = Banco(gl)
    b3.pintar(0.0, spin=1.0, **par)
    salto = b3.pintar(100.0, spin=1.0, **par)
    est9 = estatico(9.0)
    informar(dif_media(salto, est9) < 0.3, "clock jump of 100 s: rotation limited to dt=0.25 s (9 degrees)")
    # spin=0 after spinning freezes the object where it is (no return jump)
    b5 = Banco(gl)
    b5.pintar(0.0, spin=1.0, **par)
    b5.pintar(0.25, spin=1.0, **par)
    congelado = b5.pintar(0.5, spin=0.0, **par)
    b5.pintar(0.75, spin=0.0, **par)
    informar(dif_media(congelado, b5.pintar(5.0, spin=0.0, **par)) < 0.01,
             "spin -> 0 freezes the object at its angle (without returning to 0)")
    b5.liberar()
    guardar("c_giro.png", sobre_fondo(quieto), sobre_fondo(auto), sobre_fondo(mas))
    # the rotation does not depend on ctx.speed or ctx.tiempo
    b4 = Banco(gl)
    b4.ctx.speed = 3.0
    b4.pintar(0.0, spin=1.0, speed=3.0, **par)
    for k in range(1, 5):
        v3 = b4.pintar(0.25 * k, spin=1.0, speed=3.0, **par)
    informar(dif_media(v3, auto) < 0.3, "the rotation does not depend on the global speed")
    informar(gl.glGetError() == 0, "glGetError == 0")
    for x in (b, b2, b3, b4):
        x.liberar()


# ---------------------------------------------------------------------------------------
# d) pulso
# ---------------------------------------------------------------------------------------
def prueba_d(gl):
    print("\n[d] pulse")
    b = Banco(gl)
    par = dict(model="icosphere", material="cobre")
    w0 = ancho_alto(caja(b.pintar(0.0, pulse=0.0, **par)))[0]
    w1 = ancho_alto(caja(b.pintar(0.04, pulse=1.0, **par)))[0]
    informar(abs(w1 / float(w0) - 1.30) <= 0.06, "pulse=1: +30%% scale instantly (%.3fx)" % (w1 / float(w0)))
    w2 = ancho_alto(caja(b.pintar(0.24, pulse=0.0, **par)))[0]
    informar(1.0 < w2 / float(w0) < w1 / float(w0), "after 0.2 s it falls down the path (%.3fx)" % (w2 / float(w0)))
    w3 = ancho_alto(caja(b.pintar(0.74, pulse=0.0, **par)))[0]
    informar(abs(w3 / float(w0) - 1.0) <= 0.03, "after 0.5 s more almost back (%.3fx)" % (w3 / float(w0)))
    ref = b.pintar(2.0, pulse=0.0, **par)
    pul = b.pintar(2.04, pulse=1.0, **par)
    informar(color_medio(pul).sum() > color_medio(ref).sum(), "the pulse reinforces the border brightness (%.0f > %.0f)"
             % (color_medio(pul).sum(), color_medio(ref).sum()))
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# e) materiales
# ---------------------------------------------------------------------------------------
MATERIALES = ["weave", "cobre", "cian", "holograma", "cromo"]


def prueba_e(gl):
    print("\n[e] materiales, hue, luz, level")
    b = Banco(gl)
    colores, imgs = {}, []
    for m in MATERIALES:
        img = b.pintar(1.0, model="supershape", material=m, rotX=20.0)
        colores[m] = color_medio(img)
        luma = img[..., :3].astype(np.float32).mean(axis=2)[img[..., 3] >= 250]
        informar(colores[m].sum() > 30 and luma.std() > 8 and cobertura(img) > 0.02,
                 "%-9s color medio %s, variacion interna (desv.) %.1f"
                 % (m, np.round(colores[m]).astype(int).tolist(), luma.std()))
        imgs.append(sobre_fondo(img))
        guardar("material_%s.png" % m, imgs[-1])
    minimo = min((np.linalg.norm(colores[a] - colores[c]), a, c) for i, a in enumerate(MATERIALES)
                 for c in MATERIALES[i + 1:])
    informar(minimo[0] > 10, "the materials are distinguishable by pairs (minimum %.1f between %s and %s)" % minimo)
    mosaico("materiales.png", imgs, 3)
    # the same torus with each material, to also see the texture
    toros = [sobre_fondo(b.pintar(1.0, model="torus", material=m)) for m in MATERIALES]
    mosaico("materiales_toro.png", toros, 3)

    # hue: has hologram and chrome, not the textures
    for m, debe in (("weave", False), ("cian", False), ("holograma", True), ("cromo", True)):
        a = color_medio(b.pintar(1.0, model="icosphere", material=m, hue=0.0))
        c = color_medio(b.pintar(1.0, model="icosphere", material=m, hue=0.5))
        dif = float(np.abs(a - c).max())
        informar((dif > 12) if debe else (dif < 1.0), "hue 0 -> .5 in %-9s: color difference %.1f (%s)"
                 % (m, dif, "tine" if debe else "should not tint"))
    # light and level
    l1 = b.pintar(1.0, model="icosphere", material="cobre", luz=35.0)
    l2 = b.pintar(1.0, model="icosphere", material="cobre", luz=-100.0)
    informar(dif_media(l1, l2) > 1.0, "light 35 -> -100 moves the shading (avg. diff %.2f)" % dif_media(l1, l2))
    ys, xs = np.nonzero(l1[..., 3] > 200)
    mitad = xs.mean()
    izq = lambda im: im[..., :3].astype(np.float32).mean(axis=2)[:, :int(mitad)][im[:, :int(mitad), 3] > 200].mean()
    der = lambda im: im[..., :3].astype(np.float32).mean(axis=2)[:, int(mitad):][im[:, int(mitad):, 3] > 200].mean()
    informar(der(l1) > izq(l1) and izq(l2) > der(l2),
             "the light illuminates the correct side: light 35 -> right %.0f > left %.0f; light -100 -> left %.0f > right %.0f"
             % (der(l1), izq(l1), izq(l2), der(l2)))
    lo = color_medio(b.pintar(1.0, model="icosphere", material="cobre", level=0.0)).sum()
    hi = color_medio(b.pintar(1.0, model="icosphere", material="cobre", level=1.0)).sum()
    informar(hi > lo * 1.15, "level modulates the light intensity (%.0f -> %.0f)" % (lo, hi))
    informar(b.fuente.estado().get("error") is None, "no shader/texture compilation errors")
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# f) fondo transparente
# ---------------------------------------------------------------------------------------
def prueba_f(gl):
    print("\n[f] transparent background and MSAA")
    for muestras in (None, 0):
        b = Banco(gl, muestras)
        etiqueta = "MSAA %d" % b.fuente.estado()["muestras"]
        img = b.pintar(0.0, model="torus", material="cobre")
        esquinas = [img[0, 0], img[0, -1], img[-1, 0], img[-1, -1]]
        informar(all(int(p.max()) == 0 for p in esquinas), "%s: the corners are rgba = 0,0,0,0" % etiqueta)
        fuera = img[..., 3] == 0
        informar(int(img[..., :3][fuera].max()) == 0 and fuera.mean() > 0.5,
                 "%s: %.1f%% of pixels with alpha 0 and rgb 0" % (etiqueta, 100 * fuera.mean()))
        dentro = img[..., 3] > 0
        informar(bool((img[..., :3].astype(np.int16)[dentro] <= img[..., 3:4].astype(np.int16)[dentro] + 1).all()),
                 "%s: color premultiplicado (rgb <= alfa)" % etiqueta)
        parcial = float(((img[..., 3] > 0) & (img[..., 3] < 255)).sum()) / max(1, int(dentro.sum()))
        niveles = len(np.unique(img[..., 3]))
        if muestras == 0:
            informar(niveles <= 2, "%s: hard edges (alpha with %d levels)" % (etiqueta, niveles))
        else:
            informar(niveles >= 4 and parcial > 0.005,
                     "%s: soft edges (%d alpha levels, %.1f%% of the object with partial alpha)"
                     % (etiqueta, niveles, 100 * parcial))
        guardar("f_fondo_%s.png" % etiqueta.replace(" ", ""), img[..., :3], np.repeat(img[..., 3:4], 3, axis=2))
        b.liberar()
    informar(gl.glGetError() == 0, "glGetError == 0")


# ---------------------------------------------------------------------------------------
# g) on a shader with the complete Renderer and audio.bass
# ---------------------------------------------------------------------------------------
def nuevo_store(**params):
    import show
    st = show.Store()
    base = {"text": "", "hue": 0.3, "level": 0.7, "speed": 1.0}
    base.update(params)
    shader = base.pop("shader", "neon")
    st.update(base)
    st.set_shader(shader)
    return st


class BancoRenderer:
    def __init__(self, gl, store):
        self.gl, self.st = gl, store
        self.r = glshim.crear_renderer(gl, store, 0)
        self.n = 0
        self.r.render(0, 0.0)

    def pintar(self, t):
        self.n += 1
        self.gl.llamadas.clear()
        self.r.render(self.n, t)
        self.elementos = self.gl.llamadas.count("elementos")
        self.dibujos = self.gl.llamadas.count("draw")
        return np.asarray(glshim.leer(self.gl)).astype(np.int16)

    def liberar(self):
        d = getattr(self.r, "_decks", None)
        if d is not None:
            d.liberar()


def prueba_g(gl):
    import decks
    print("\n[g] object over neon (full Renderer) and audio.bass")
    obj = dict(deckA="neon", deckB="object", model="trefoil_knot", material="cian", spin=0.0, scale=1.0)
    st = nuevo_store(mix=0.0, **obj)
    b = BancoRenderer(gl, st)
    a_solo = b.pintar(2.0)
    st.update({"mix": 1.0})
    o_solo = b.pintar(2.0)
    informar(b.elementos == 1 and b.dibujos == 1,
             "mix=1: B deck only: 1 glDrawElements + final pass (%d glDrawArrays); neon is not drawn"
             % b.dibujos)
    en_objeto = o_solo.sum(axis=2) > 30
    informar(0.02 < en_objeto.mean() < 0.6, "the object is visible at mix=1 (%.1f%% of the screen)" % (100 * en_objeto.mean()))
    st.update({"mix": 0.0})
    informar(dif_media(b.pintar(2.0), a_solo) < 0.01 and b.elementos == 0,
             "mix=0: only neon, the 3D layer does not draw anything (glDrawElements=%d)" % b.elementos)
    a, ob = a_solo / 255.0, o_solo / 255.0
    guardar("g_neon_solo.png", a_solo)
    for blend in ("add", "screen", "normal"):
        st.update({"mix": 0.5, "blend": blend})
        real = b.pintar(2.0)
        esperado = np.clip(decks.componer_referencia(a, ob, 0.5, blend), 0.0, 1.0) * 255.0
        dmax = float(np.abs(real - esperado).max())
        fuera = ~en_objeto
        visible = float(np.abs(real - a_solo)[en_objeto].mean())
        fondo = float(real[fuera].mean() / max(1e-6, a_solo[fuera].mean()))
        informar(dmax <= 3 and visible > 8,
                 "%-6s mix .5: matches the formula (max diff %.1f) and the object is visible (avg diff %.1f over "
                 "the neon); background outside the object = %.2fx the neon" % (blend, dmax, visible, fondo))
        guardar("objeto_sobre_neon_%s.png" % blend, a_solo, o_solo, real)
    st.update({"mix": 0.5, "blend": "add"})
    mezcla = b.pintar(2.0)
    guardar("objeto_sobre_neon_mix05.png", mezcla)
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()

    # audio.bass -> scale by the real Store until the pixel
    print("  audio.bass linked to scale (low .5, high 2.0)")
    st = nuevo_store(mix=1.0, deckA="neon", deckB="object", model="icosphere", material="cobre", spin=0.0)
    st.configure({"duration": 1, "loop": False,
                  "base": {"mix": 1.0, "deckB": "object", "model": "icosphere", "material": "cobre",
                           "spin": 0.0, "text": ""},
                  "bindings": [{"source": "audio.bass", "param": "scale", "low": 0.5, "high": 2.0}]})
    b = BancoRenderer(gl, st)
    anchos = {}
    for v in (0.0, 0.5, 1.0):
        st.input({"source": "audio.bass", "value": v})
        efectivo = st.snapshot()["scale"]
        img = b.pintar(2.0)
        ys, xs = np.nonzero(img.sum(axis=2) > 40)
        anchos[v] = (xs.max() - xs.min() + 1, efectivo)
    esperados = {0.0: 0.5, 0.5: 1.25, 1.0: 2.0}
    for v in (0.0, 0.5, 1.0):
        informar(abs(anchos[v][1] - esperados[v]) < 1e-6,
                 "audio.bass=%.1f -> scale=%.3f in the Store (expected %.2f), width on screen %d px"
                 % (v, anchos[v][1], esperados[v], anchos[v][0]))
    informar(anchos[0.0][0] < anchos[0.5][0] < anchos[1.0][0], "the on-screen size grows with audio.bass: %s"
             % [int(anchos[v][0]) for v in (0.0, 0.5, 1.0)])
    r = anchos[1.0][0] / float(anchos[0.0][0])
    informar(3.2 < r < 4.8, "the bass 1 / bass 0 width ratio is %.2f (expected ~4 = 2.0/.5)" % r)
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# h) Escena3D reutilizable
# ---------------------------------------------------------------------------------------
def plano(cuadrado, z=0.0, nombre="plano"):
    import decks_object as o
    s = cuadrado
    pos = [-s, -s, z, s, -s, z, s, s, z, -s, s, z]
    nor = [0, 0, 1] * 4
    uv = [0, 0, 1, 0, 1, 1, 0, 1]
    return o.DatosMalla(pos, nor, uv, [0, 1, 2, 0, 2, 3], nombre)


def esfera_plana(n_lon, n_lat):
    """Sphere with unshared vertices (flat shading): many vertices with few triangles."""
    import decks_object as o
    pos, nor, uv, idx = [], [], [], []

    def punto(i, j):
        th, ph = math.pi * j / n_lat, 2 * math.pi * i / n_lon
        return (math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph))

    for j in range(n_lat):
        for i in range(n_lon):
            c = [punto(i, j), punto(i + 1, j), punto(i + 1, j + 1), punto(i, j + 1)]
            for tri in ((0, 1, 2), (0, 2, 3)):
                for k in tri:
                    p = c[k]
                    idx.append(len(pos) // 3)
                    pos += p
                    nor += p
                    uv += (i / float(n_lon), j / float(n_lat))
    return o.DatosMalla(pos, nor, uv, idx, "esfera_plana")


def prueba_h(gl):
    import decks
    import decks_object as o
    print("\n[h] Escena3D reutilizable")
    vao = gl.glGenVertexArrays(1)
    gl.glBindVertexArray(vao)
    fbo, tex_deck = decks.crear_fbo(gl, W, H)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glViewport(0, 0, W, H)
    esc = o.Escena3D(gl, W, H)
    informar(esc.muestras >= 2, "destination with MSAA %dx" % esc.muestras)

    # depth: the near plane wins over the far plane even if it is drawn before or after
    cerca = esc.subir_malla(plano(0.8, 0.0))
    lejos = esc.subir_malla(plano(1.6, -1.0))
    solo = {}
    esc.comenzar()
    esc.dibujar_malla(cerca, o.Escena3D.matriz_modelo(), "cobre")
    solo["cerca"] = leer_textura(gl, esc.terminar())
    esc.comenzar()
    esc.dibujar_malla(lejos, o.Escena3D.matriz_modelo(), "cian")
    solo["lejos"] = leer_textura(gl, esc.terminar())
    resultados = []
    for orden in ("cerca,lejos", "lejos,cerca"):
        esc.comenzar()
        gl.llamadas.clear()
        for que in orden.split(","):
            esc.dibujar_malla(cerca if que == "cerca" else lejos, o.Escena3D.matriz_modelo(),
                              "cobre" if que == "cerca" else "cian")
        n = gl.llamadas.count("elementos")
        resultados.append((leer_textura(gl, esc.terminar()), n))
    zona = solo["cerca"][..., 3] > 250
    for (img, n), orden in zip(resultados, ("cerca,lejos", "lejos,cerca")):
        d = float(np.abs(img[..., :3].astype(np.int16) - solo["cerca"][..., :3].astype(np.int16))[zona].mean())
        informar(d < 3 and n == 2, "depth (order %s): in overlap, the near one is visible (diff. %.2f), %d drawings"
                 % (orden, d, n))
    informar(float(np.abs(resultados[0][0].astype(np.int16) - resultados[1][0].astype(np.int16)).max()) <= 2,
             "the drawing order does not change the image")
    guardar("h_profundidad.png", sobre_fondo(solo["cerca"]), sobre_fondo(solo["lejos"]),
            sobre_fondo(resultados[1][0]))
    informar(cerca.tipo_indice == "H", "small mesh: 16-bit indices")

    # 32-bit indices (more than 65535 vertices)
    grande = esfera_plana(150, 85)
    informar(grande.n_vertices > 65535 and grande.triangulos <= o.MAX_TRIANGULOS,
             "test sphere: %d vertices, %d triangles" % (grande.n_vertices, grande.triangulos))
    mg = esc.subir_malla(grande)
    esc.comenzar()
    esc.dibujar_malla(mg, o.Escena3D.matriz_modelo(escala=1.2), "cobre")
    img = leer_textura(gl, esc.terminar())
    informar(mg.tipo_indice == "I" and cobertura(img) > 0.1, "32-bit indices: type %s, coverage %.1f%%"
             % (mg.tipo_indice, 100 * cobertura(img)))
    guardar("h_malla_grande.png", sobre_fondo(img))

    # camera and light
    esc.camara.ojo = (0.0, 0.0, 8.0)
    esc.comenzar()
    esc.dibujar_malla(cerca, o.Escena3D.matriz_modelo(), "cobre")
    lejana = leer_textura(gl, esc.terminar())
    informar(ancho_alto(caja(lejana))[0] < 0.7 * ancho_alto(caja(solo["cerca"]))[0],
             "moving the camera away shrinks the object (%d -> %d px)" % (ancho_alto(caja(solo["cerca"]))[0],
                                                                  ancho_alto(caja(lejana))[0]))
    esc.camara.ojo = (0.0, 0.0, 4.0)
    px, py, pz = esc.posicion_pantalla(1.0, 1.0)
    informar(abs(px - 4.0 * math.tan(math.radians(20)) * W / H) < 1e-6 and abs(py - 4.0 * math.tan(math.radians(20))) < 1e-6,
             "posicion_pantalla(1,1) = (%.3f, %.3f): screen edge at z=0" % (px, py))

    # the cache frees the buffers it evicts
    esc2 = o.Escena3D(gl, W, H, 0)
    esc2.cache.max_mallas = 2
    gl.borrados["buffers"] = gl.borrados["vaos"] = 0
    for nombre in MODELOS[:4]:
        esc2.malla_obj(nombre, o.ruta_modelo(nombre))
    informar(len(esc2.cache) == 2 and gl.borrados["buffers"] == 4 and gl.borrados["vaos"] == 2,
             "LRU cache of 2 meshes: evict 2 and free %d buffers and %d VAO" % (gl.borrados["buffers"], gl.borrados["vaos"]))
    esc2.liberar()
    esc.liberar()
    informar(gl.glGetError() == 0, "glGetError == 0 after releasing")

    # fallback without MSAA with a driver that does not support it
    gl2 = abrir(ShimSinMSAA)
    gl2.glBindVertexArray(gl2.glGenVertexArrays(1))
    esc3 = o.Escena3D(gl2, W, H, 4)
    m = esc3.subir_malla(plano(0.8))
    esc3.comenzar()
    esc3.dibujar_malla(m, o.Escena3D.matriz_modelo(), "weave")
    img = leer_textura(gl2, esc3.terminar())
    informar(esc3.muestras == 0 and cobertura(img) > 0.05 and gl2.glGetError() == 0,
             "no multisample renderbuffers: falls to no MSAA, draws and does not leave GL error")
    esc3.liberar()


# ---------------------------------------------------------------------------------------
# j) wireframe and X-rays
# ---------------------------------------------------------------------------------------
def prueba_j(gl):
    print("\n[j] wireframe materials")
    res = {}
    for mat in ("cian", "alambre", "rayosx"):
        b = Banco(gl)
        img = b.pintar(0.0, model="torus", material=mat)
        res[mat] = img
        informar(b.restaurado, "%s: GL state restored" % mat)
        informar(gl.glGetError() == 0, "%s: glGetError == 0" % mat)
        guardar("j_%s.png" % mat, img[..., :3], np.repeat(img[..., 3:4], 3, axis=2))
        b.liberar()
    cob = {k: cobertura(v) for k, v in res.items()}
    print("  cobertura: " + ", ".join("%s %.1f%%" % (k, 100 * v) for k, v in cob.items()))
    informar(0.01 < cob["alambre"] < 0.8 * cob["cian"], "wireframe: only lines (coverage much less than solid)")
    informar(cob["rayosx"] > cob["alambre"] * 1.2, "x-rays: also see the back edges (more lines than wireframe)")
    verde = res["alambre"][..., 1].astype(int)[res["alambre"][..., 3] > 0]
    informar(len(verde) > 0 and verde.mean() > 80, "alambre: color cian-verdoso visible")


# ---------------------------------------------------------------------------------------
# i) rendimiento informativo
# ---------------------------------------------------------------------------------------
def prueba_i(gl):
    import decks_object as o
    print("\n[i] informative times (Desk on PC; NOT extrapolable to Pi 4)")
    print("  " + gl.descripcion)
    for nombre in MODELOS:
        t0 = time.perf_counter()
        d = o.cargar_obj(o.ruta_modelo(nombre))
        t = (time.perf_counter() - t0) * 1000
        print("  analysis %-13s %5d vertices %5d triangles: %6.1f ms" % (nombre, d.n_vertices, d.triangulos, t))
    for muestras in (4, 0):
        b = Banco(gl, muestras)
        b.pintar(0.0, model="trefoil_knot")
        gl.glFinish()
        n = 30
        t0 = time.perf_counter()
        for k in range(n):
            b.pintar(k * 0.04, model="trefoil_knot", spin=1.0)
        gl.glFinish()
        print("  full frame trefoil_knot (4800 triangles), MSAA %d: %.1f ms (includes CPU read of the test)"
              % (muestras, (time.perf_counter() - t0) / n * 1000))
        b.liberar()
    t0 = time.perf_counter()
    b = Banco(gl)
    b.pintar(0.0, model="supershape")
    b.pintar(0.0, model="torus")
    gl.glFinish()
    print("  model change (analysis + upload + first draw): %.1f ms" % ((time.perf_counter() - t0) * 1000))
    b.liberar()
    informar(gl.glGetError() == 0, "glGetError == 0")


PRUEBAS = dict(a=prueba_a, b=prueba_b, c=prueba_c, d=prueba_d, e=prueba_e, f=prueba_f, g=prueba_g, h=prueba_h,
               i=prueba_i, j=prueba_j)


def main():
    global SALIDA
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=SALIDA, help="directory of the PNGs")
    ap.add_argument("--solo", default=",".join(PRUEBAS), help="tests to run, e.g. a,c,g")
    args = ap.parse_args()
    SALIDA = args.salida
    os.makedirs(SALIDA, exist_ok=True)
    gl = abrir()
    glshim.instalar_shaderbang()
    print("GL: " + gl.descripcion)
    for k in args.solo.split(","):
        PRUEBAS[k.strip()](gl)
    print("\n%s: %d failures" % ("ALL OK" if not fallos else "THERE ARE FAILURES", len(fallos)))
    for f in fallos:
        print("  - " + f)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
