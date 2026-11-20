#!/usr/bin/env python3
"""Verificaciones numericas de la capa de objetos 3D (decks_object.py) con GLES REAL (Mesa/EGL).

Uso (desde live/shaderdesk):
    python3 tools/globject.py [--salida DIR] [--solo a,b,c,d,e,f,g,h,i]

  a  los 7 modelos de assets/models aparecen (cobertura > 0), centrados, sin error GL; la fuente
     deja FBO, VAO, viewport y profundidad como los encontro; una sola llamada de dibujo por objeto.
  b  rotY gira el objeto, scale lo agranda (proporcional), posX/posY lo desplazan por pantalla,
     rotZ lo hace rodar.
  c  giro automatico (spin): avanza con el reloj, la rotacion manual SE SUMA, no depende de la
     velocidad, dos render en el mismo instante son identicos (decks A y B comparten fuente).
  d  pulso: golpe de escala inmediato y caida.
  e  materiales: los cinco cambian el color medio, hue tine solo holograma/cromo, luz y level
     cambian el sombreado.
  f  fondo transparente: rgba = 0 fuera del objeto, color premultiplicado, bordes suaves con MSAA.
  g  el objeto sobre un shader (neon) con el Renderer completo a mix .5 (normal/add/screen)
     coincide con la formula de mezcla y se ve; audio.bass -> scale por el Store llega al render.
  h  la capa 3D reutilizable (Escena3D): mallas propias, profundidad con varios objetos, indices
     de 32 bits (mas de 65535 vertices), cache LRU libera buffers, fallback sin MSAA.
  i  rendimiento informativo (analisis de OBJ y fotogramas en Mesa; NO vale para la Pi).

Sale con codigo 0 si todo pasa. Las imagenes se guardan en --salida."""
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
# Shim ampliado: buffers, renderbuffers, blit, matrices y glDrawElements
# ---------------------------------------------------------------------------------------
def _direccion(datos):
    """Direccion de memoria de un array ctypes, bytes o None (para los parametros void*)."""
    if datos is None:
        return None
    if isinstance(datos, (bytes, bytearray)):
        return C.cast(C.c_char_p(bytes(datos)), C.c_void_p).value
    return C.addressof(datos)


class ShimObj(glshim.Shim):
    """glshim.Shim mas lo que necesita la capa de objetos, con firmas estilo PyOpenGL."""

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

    # --- buffers y VAO ---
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

    # --- renderbuffers, profundidad y blit ---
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
    """Como un driver sin renderbuffers multimuestra: la escena debe caer sola a sin MSAA."""

    def glRenderbufferStorageMultisample(self, *a):
        raise RuntimeError("sin multimuestra (simulado)")


def abrir(clase=ShimObj):
    anterior = glshim.Shim
    glshim.Shim = clase
    try:
        return glshim.abrir(W, H)
    finally:
        glshim.Shim = anterior


# ---------------------------------------------------------------------------------------
# Utilidades de imagen
# ---------------------------------------------------------------------------------------
def leer_textura(gl, tex):
    """Pixeles RGBA (H, W, 4) uint8 de una textura, de arriba abajo, sin tocar el FBO activo."""
    previo = gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING)
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex, 0)
    datos = gl.glReadPixels(0, 0, W, H, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, previo)
    gl.glDeleteFramebuffers([fbo])
    return np.frombuffer(datos, np.uint8).reshape(H, W, 4)[::-1].copy()


def sobre_fondo(rgba, fondo=(34, 38, 48)):
    """RGBA premultiplicado -> RGB sobre un fondo liso (para verlo en un PNG)."""
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    rgb = rgba[..., :3].astype(np.float32) + (1.0 - a) * np.array(fondo, np.float32)
    return np.clip(rgb, 0, 255).astype(np.uint8)


def caja(rgba, umbral=16):
    """(x0, y0, x1, y1) de los pixeles con alfa > umbral, o None."""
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
    """Color medio (0..255) de los pixeles del objeto (alfa casi completo)."""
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
    """Rejilla de imagenes HxWx3 reducidas a la mitad."""
    pequenas = [np.asarray(Image.fromarray(i).resize((W // 2, H // 2), Image.LANCZOS)) for i in imagenes]
    while len(pequenas) % columnas:
        pequenas.append(np.zeros_like(pequenas[0]))
    filas = [np.concatenate(pequenas[k:k + columnas], axis=1) for k in range(0, len(pequenas), columnas)]
    ruta = os.path.join(SALIDA, nombre)
    Image.fromarray(np.concatenate(filas, axis=0)).save(ruta)
    return ruta


# ---------------------------------------------------------------------------------------
# Banco: la fuente "object" real con un Contexto como el de decks.py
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
        """Deja FBO 0 y VAO 0 enlazados, como los encuentra un Renderer nuevo (otras pruebas dependen de ello)."""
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
            raise AssertionError("render debe devolver el id de la textura de la escena, no %r" % (tex,))
        img = leer_textura(gl, tex)
        self._soltar()
        return img

    def liberar(self):
        self.fuente.release()
        self._soltar()


MODELOS = ["adn", "ancho_constante", "beveled_cube", "bipiramide", "blub", "bob", "botella_klein", "cilindro_tapas", "ciudad", "csaszar", "doble_anillo", "dodecaedro", "esfera_uv", "estrella_cristal", "icosphere", "mobius", "octaedro", "oloid", "papel_arrugado", "prism", "spot", "supershape", "terrain", "tetraedro", "torre_reticular", "torus", "torus_knot_2_5", "trefoil_knot"]


# ---------------------------------------------------------------------------------------
# a) modelos
# ---------------------------------------------------------------------------------------
def prueba_a(gl):
    import decks_object
    print("\n[a] los %d modelos" % len(MODELOS))
    b = Banco(gl)
    informar(sorted(decks_object.modelos_disponibles()) == sorted(MODELOS),
             "modelos_disponibles() == los OBJ esperados: %s" % decks_object.modelos_disponibles())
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
        informar(cobertura(img) > 0.02 and centrado and "error" not in est and est["modelo"] == nombre,
                 "%-13s cobertura %.1f%%, caja %dx%d centro (%.0f,%.0f), %d triangulos, muestras=%d"
                 % (nombre, 100 * cobertura(img), w, h, cx, cy, est["triangulos"], est["muestras"]))
        informar(b.elementos == 1, "%-13s una sola llamada de dibujo (%d)" % (nombre, b.elementos))
        informar(b.restaurado, "%-13s FBO, VAO, viewport, profundidad y blend restaurados" % nombre)
        imgs.append(sobre_fondo(img))
        guardar("modelo_%s.png" % nombre, imgs[-1])
    mosaico("modelos.png", imgs, 4)
    informar(gl.glGetError() == 0, "glGetError == 0")
    est = b.fuente.estado()
    b.pintar(0.0, model="no_existe")
    est2 = b.fuente.estado()
    informar("error" in est2 and est2["modelo"] == MODELOS[-1],
             "modelo desconocido: sigue con el anterior y avisa (%s)" % est2.get("error"))
    b.pintar(0.0, model="../../etc/passwd")
    informar("error" in b.fuente.estado(), "modelo con ruta traversal rechazado")
    informar(gl.glGetError() == 0, "glGetError == 0 tras los modelos invalidos")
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
    informar(d > 1.0, "rotY 0 -> 40 cambia la imagen (dif. media %.2f)" % d)
    informar(dif_media(base, b.pintar(0.0, model="trefoil_knot", material="cobre")) < 0.01,
             "mismos parametros -> misma imagen")
    inclina = b.pintar(0.0, model="trefoil_knot", material="cobre", rotX=50.0)
    informar(dif_media(base, inclina) > 1.0, "rotX 50 cambia la imagen (%.2f)" % dif_media(base, inclina))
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
        informar(abs(r - esc) <= 0.12 * esc, "scale %.1f: ancho %d px, %.2fx el de scale=1 (esperado ~%.1f)"
                 % (esc, anchos[esc], r, esc))
    guardar("b_escala.png", *imgs[:3])
    cob = [cobertura(b.pintar(0.0, model="icosphere", scale=s)) for s in (1.0, 2.0)]
    informar(2.8 < cob[1] / cob[0] < 4.6, "cobertura x%.2f al duplicar scale (esperado ~4)" % (cob[1] / cob[0]))

    ref = caja(b.pintar(0.0, model="icosphere", scale=0.4))
    cx0, cy0 = centro(ref)
    for px, py in ((0.5, 0.0), (-0.5, 0.0), (0.0, 0.5), (0.0, -0.5)):
        img = b.pintar(0.0, model="icosphere", scale=0.4, posX=px, posY=py)
        cx, cy = centro(caja(img))
        ex, ey = cx0 + px * W / 2.0, cy0 - py * H / 2.0
        informar(abs(cx - ex) <= 8 and abs(cy - ey) <= 8,
                 "posX=%+.1f posY=%+.1f: centro (%.0f,%.0f), esperado (%.0f,%.0f)" % (px, py, cx, cy, ex, ey))
    borde = b.pintar(0.0, model="icosphere", scale=0.5, posX=1.0, posY=-1.0)
    informar(cobertura(borde) > 0.0005, "posX=1 posY=-1 deja el objeto en la esquina visible (%.2f%%)"
             % (100 * cobertura(borde)))

    v = b.pintar(0.0, model="prism", rotZ=0.0)
    h2 = b.pintar(0.0, model="prism", rotZ=90.0)
    (wv, hv), (wh, hh) = ancho_alto(caja(v)), ancho_alto(caja(h2))
    informar(hv > wv and wh > hh, "rotZ 0 -> 90 voltea el prisma: %dx%d -> %dx%d" % (wv, hv, wh, hh))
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
    informar(dif_media(quieto, quieto2) < 0.01, "spin=0: el objeto no se mueve con el tiempo")
    # spin=1 durante 1 s en pasos de 0.25 s (el tope de dt es 0.25) = 36 grados
    def estatico(rot_y):
        """Referencia: la misma pose con una fuente nueva y spin=0 (una fuente que ya giro conserva su angulo)."""
        e = Banco(gl)
        img = e.pintar(1.0, spin=0.0, rotY=rot_y, **par)
        e.liberar()
        return img

    b = Banco(gl)
    b.pintar(0.0, spin=1.0, **par)
    for k in range(1, 5):
        auto = b.pintar(0.25 * k, spin=1.0, **par)
    estatico36 = estatico(36.0)
    informar(dif_media(auto, quieto) > 1.0, "spin=1 durante 1 s cambia la imagen (%.2f)" % dif_media(auto, quieto))
    d = dif_media(auto, estatico36)
    informar(d < 0.3, "spin=1 durante 1 s == rotY=36 estatico (dif. media %.3f)" % d)
    # la rotacion manual SE SUMA al giro automatico
    mas = b.pintar(1.0, spin=1.0, rotY=36.0, **par)
    est72 = estatico(72.0)
    informar(dif_media(mas, est72) < 0.3, "spin (36) + rotY=36 == rotY=72 (dif. media %.3f)" % dif_media(mas, est72))
    informar(dif_media(mas, estatico36) > 1.0, "la suma se distingue de solo el spin (%.2f)" % dif_media(mas, estatico36))
    # dos render en el mismo instante (decks A y B con la misma fuente) son identicos
    otra = b.pintar(1.0, spin=1.0, rotY=36.0, **par)
    informar(dif_media(mas, otra) < 0.01, "segundo render del mismo fotograma identico (dt = 0)")
    # sentido negativo
    b2 = Banco(gl)
    b2.pintar(0.0, spin=-1.0, **par)
    for k in range(1, 5):
        neg = b2.pintar(0.25 * k, spin=-1.0, **par)
    est_neg = estatico(-36.0)
    informar(dif_media(neg, est_neg) < 0.3, "spin=-1 gira al reves (== rotY=-36, dif. %.3f)" % dif_media(neg, est_neg))
    # un salto de reloj grande no da un latigazo: dt acotado a 0.25 s
    b3 = Banco(gl)
    b3.pintar(0.0, spin=1.0, **par)
    salto = b3.pintar(100.0, spin=1.0, **par)
    est9 = estatico(9.0)
    informar(dif_media(salto, est9) < 0.3, "salto de reloj de 100 s: giro acotado a dt=0.25 s (9 grados)")
    # spin=0 despues de girar congela el objeto donde esta (sin salto de vuelta)
    b5 = Banco(gl)
    b5.pintar(0.0, spin=1.0, **par)
    b5.pintar(0.25, spin=1.0, **par)
    congelado = b5.pintar(0.5, spin=0.0, **par)
    b5.pintar(0.75, spin=0.0, **par)
    informar(dif_media(congelado, b5.pintar(5.0, spin=0.0, **par)) < 0.01,
             "spin -> 0 congela el objeto en su angulo (sin volver a 0)")
    b5.liberar()
    guardar("c_giro.png", sobre_fondo(quieto), sobre_fondo(auto), sobre_fondo(mas))
    # el giro no depende de ctx.speed ni de ctx.tiempo
    b4 = Banco(gl)
    b4.ctx.speed = 3.0
    b4.pintar(0.0, spin=1.0, speed=3.0, **par)
    for k in range(1, 5):
        v3 = b4.pintar(0.25 * k, spin=1.0, speed=3.0, **par)
    informar(dif_media(v3, auto) < 0.3, "el giro no depende de la velocidad global")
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
    informar(abs(w1 / float(w0) - 1.30) <= 0.06, "pulse=1: +30%% de escala al instante (%.3fx)" % (w1 / float(w0)))
    w2 = ancho_alto(caja(b.pintar(0.24, pulse=0.0, **par)))[0]
    informar(1.0 < w2 / float(w0) < w1 / float(w0), "tras 0.2 s cae por el camino (%.3fx)" % (w2 / float(w0)))
    w3 = ancho_alto(caja(b.pintar(0.74, pulse=0.0, **par)))[0]
    informar(abs(w3 / float(w0) - 1.0) <= 0.03, "tras 0.5 s mas casi ha vuelto (%.3fx)" % (w3 / float(w0)))
    ref = b.pintar(2.0, pulse=0.0, **par)
    pul = b.pintar(2.04, pulse=1.0, **par)
    informar(color_medio(pul).sum() > color_medio(ref).sum(), "el pulso refuerza el brillo del borde (%.0f > %.0f)"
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
    informar(minimo[0] > 10, "los materiales se distinguen por pares (minimo %.1f entre %s y %s)" % minimo)
    mosaico("materiales.png", imgs, 3)
    # el mismo toro con cada material, para ver tambien la textura
    toros = [sobre_fondo(b.pintar(1.0, model="torus", material=m)) for m in MATERIALES]
    mosaico("materiales_toro.png", toros, 3)

    # hue: tine holograma y cromo, no las texturas
    for m, debe in (("weave", False), ("cian", False), ("holograma", True), ("cromo", True)):
        a = color_medio(b.pintar(1.0, model="icosphere", material=m, hue=0.0))
        c = color_medio(b.pintar(1.0, model="icosphere", material=m, hue=0.5))
        dif = float(np.abs(a - c).max())
        informar((dif > 12) if debe else (dif < 1.0), "hue 0 -> .5 en %-9s: dif. de color %.1f (%s)"
                 % (m, dif, "tine" if debe else "no debe tintar"))
    # luz y level
    l1 = b.pintar(1.0, model="icosphere", material="cobre", luz=35.0)
    l2 = b.pintar(1.0, model="icosphere", material="cobre", luz=-100.0)
    informar(dif_media(l1, l2) > 1.0, "luz 35 -> -100 mueve el sombreado (dif. media %.2f)" % dif_media(l1, l2))
    ys, xs = np.nonzero(l1[..., 3] > 200)
    mitad = xs.mean()
    izq = lambda im: im[..., :3].astype(np.float32).mean(axis=2)[:, :int(mitad)][im[:, :int(mitad), 3] > 200].mean()
    der = lambda im: im[..., :3].astype(np.float32).mean(axis=2)[:, int(mitad):][im[:, int(mitad):, 3] > 200].mean()
    informar(der(l1) > izq(l1) and izq(l2) > der(l2),
             "la luz ilumina el lado correcto: luz 35 -> derecha %.0f > izq. %.0f; luz -100 -> izq. %.0f > der. %.0f"
             % (der(l1), izq(l1), izq(l2), der(l2)))
    lo = color_medio(b.pintar(1.0, model="icosphere", material="cobre", level=0.0)).sum()
    hi = color_medio(b.pintar(1.0, model="icosphere", material="cobre", level=1.0)).sum()
    informar(hi > lo * 1.15, "level modula la intensidad de la luz (%.0f -> %.0f)" % (lo, hi))
    informar(b.fuente.estado().get("error") is None, "sin errores de compilacion de shaders/texturas")
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# f) fondo transparente
# ---------------------------------------------------------------------------------------
def prueba_f(gl):
    print("\n[f] fondo transparente y MSAA")
    for muestras in (None, 0):
        b = Banco(gl, muestras)
        etiqueta = "MSAA %d" % b.fuente.estado()["muestras"]
        img = b.pintar(0.0, model="torus", material="cobre")
        esquinas = [img[0, 0], img[0, -1], img[-1, 0], img[-1, -1]]
        informar(all(int(p.max()) == 0 for p in esquinas), "%s: las esquinas son rgba = 0,0,0,0" % etiqueta)
        fuera = img[..., 3] == 0
        informar(int(img[..., :3][fuera].max()) == 0 and fuera.mean() > 0.5,
                 "%s: %.1f%% de pixeles con alfa 0 y rgb 0" % (etiqueta, 100 * fuera.mean()))
        dentro = img[..., 3] > 0
        informar(bool((img[..., :3].astype(np.int16)[dentro] <= img[..., 3:4].astype(np.int16)[dentro] + 1).all()),
                 "%s: color premultiplicado (rgb <= alfa)" % etiqueta)
        parcial = float(((img[..., 3] > 0) & (img[..., 3] < 255)).sum()) / max(1, int(dentro.sum()))
        niveles = len(np.unique(img[..., 3]))
        if muestras == 0:
            informar(niveles <= 2, "%s: bordes duros (alfa de %d niveles)" % (etiqueta, niveles))
        else:
            informar(niveles >= 4 and parcial > 0.005,
                     "%s: bordes suavizados (%d niveles de alfa, %.1f%% del objeto con alfa parcial)"
                     % (etiqueta, niveles, 100 * parcial))
        guardar("f_fondo_%s.png" % etiqueta.replace(" ", ""), img[..., :3], np.repeat(img[..., 3:4], 3, axis=2))
        b.liberar()
    informar(gl.glGetError() == 0, "glGetError == 0")


# ---------------------------------------------------------------------------------------
# g) sobre un shader con el Renderer completo y audio.bass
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
    print("\n[g] objeto sobre neon (Renderer completo) y audio.bass")
    obj = dict(deckA="neon", deckB="object", model="trefoil_knot", material="cian", spin=0.0, scale=1.0)
    st = nuevo_store(mix=0.0, **obj)
    b = BancoRenderer(gl, st)
    a_solo = b.pintar(2.0)
    st.update({"mix": 1.0})
    o_solo = b.pintar(2.0)
    informar(b.elementos == 1 and b.dibujos == 1,
             "mix=1: solo el deck B: 1 glDrawElements + la pasada final (%d glDrawArrays); el neon no se dibuja"
             % b.dibujos)
    en_objeto = o_solo.sum(axis=2) > 30
    informar(0.02 < en_objeto.mean() < 0.6, "el objeto se ve a mix=1 (%.1f%% de la pantalla)" % (100 * en_objeto.mean()))
    st.update({"mix": 0.0})
    informar(dif_media(b.pintar(2.0), a_solo) < 0.01 and b.elementos == 0,
             "mix=0: solo neon, la capa 3D no dibuja nada (glDrawElements=%d)" % b.elementos)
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
                 "%-6s mix .5: coincide con la formula (dif. max %.1f) y el objeto se ve (dif. media %.1f sobre "
                 "el neon); fondo fuera del objeto = %.2fx el neon" % (blend, dmax, visible, fondo))
        guardar("objeto_sobre_neon_%s.png" % blend, a_solo, o_solo, real)
    st.update({"mix": 0.5, "blend": "add"})
    mezcla = b.pintar(2.0)
    guardar("objeto_sobre_neon_mix05.png", mezcla)
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()

    # audio.bass -> scale por el Store real hasta el pixel
    print("  audio.bass enlazado a scale (low .5, high 2.0)")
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
                 "audio.bass=%.1f -> scale=%.3f en el Store (esperado %.2f), ancho en pantalla %d px"
                 % (v, anchos[v][1], esperados[v], anchos[v][0]))
    informar(anchos[0.0][0] < anchos[0.5][0] < anchos[1.0][0], "el tamano en pantalla crece con audio.bass: %s"
             % [int(anchos[v][0]) for v in (0.0, 0.5, 1.0)])
    r = anchos[1.0][0] / float(anchos[0.0][0])
    informar(3.2 < r < 4.8, "la relacion de anchos bass 1 / bass 0 es %.2f (esperado ~4 = 2.0/.5)" % r)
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
    """Esfera con vertices NO compartidos (sombreado plano): muchos vertices con pocos triangulos."""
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
    informar(esc.muestras >= 2, "destino con MSAA %dx" % esc.muestras)

    # profundidad: el plano cercano gana sobre el lejano aunque se dibuje antes o despues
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
        informar(d < 3 and n == 2, "profundidad (orden %s): en el solape se ve el cercano (dif. %.2f), %d dibujos"
                 % (orden, d, n))
    informar(float(np.abs(resultados[0][0].astype(np.int16) - resultados[1][0].astype(np.int16)).max()) <= 2,
             "el orden de dibujo no cambia la imagen")
    guardar("h_profundidad.png", sobre_fondo(solo["cerca"]), sobre_fondo(solo["lejos"]),
            sobre_fondo(resultados[1][0]))
    informar(cerca.tipo_indice == "H", "malla pequena: indices de 16 bits")

    # indices de 32 bits (mas de 65535 vertices)
    grande = esfera_plana(150, 85)
    informar(grande.n_vertices > 65535 and grande.triangulos <= o.MAX_TRIANGULOS,
             "esfera de prueba: %d vertices, %d triangulos" % (grande.n_vertices, grande.triangulos))
    mg = esc.subir_malla(grande)
    esc.comenzar()
    esc.dibujar_malla(mg, o.Escena3D.matriz_modelo(escala=1.2), "cobre")
    img = leer_textura(gl, esc.terminar())
    informar(mg.tipo_indice == "I" and cobertura(img) > 0.1, "indices de 32 bits: tipo %s, cobertura %.1f%%"
             % (mg.tipo_indice, 100 * cobertura(img)))
    guardar("h_malla_grande.png", sobre_fondo(img))

    # camara y luz
    esc.camara.ojo = (0.0, 0.0, 8.0)
    esc.comenzar()
    esc.dibujar_malla(cerca, o.Escena3D.matriz_modelo(), "cobre")
    lejana = leer_textura(gl, esc.terminar())
    informar(ancho_alto(caja(lejana))[0] < 0.7 * ancho_alto(caja(solo["cerca"]))[0],
             "alejar la camara encoge el objeto (%d -> %d px)" % (ancho_alto(caja(solo["cerca"]))[0],
                                                                  ancho_alto(caja(lejana))[0]))
    esc.camara.ojo = (0.0, 0.0, 4.0)
    px, py, pz = esc.posicion_pantalla(1.0, 1.0)
    informar(abs(px - 4.0 * math.tan(math.radians(20)) * W / H) < 1e-6 and abs(py - 4.0 * math.tan(math.radians(20))) < 1e-6,
             "posicion_pantalla(1,1) = (%.3f, %.3f): borde de la pantalla en z=0" % (px, py))

    # la cache libera los buffers que expulsa
    esc2 = o.Escena3D(gl, W, H, 0)
    esc2.cache.max_mallas = 2
    gl.borrados["buffers"] = gl.borrados["vaos"] = 0
    for nombre in MODELOS[:4]:
        esc2.malla_obj(nombre, o.ruta_modelo(nombre))
    informar(len(esc2.cache) == 2 and gl.borrados["buffers"] == 4 and gl.borrados["vaos"] == 2,
             "cache LRU de 2 mallas: expulso 2 y libero %d buffers y %d VAO" % (gl.borrados["buffers"], gl.borrados["vaos"]))
    esc2.liberar()
    esc.liberar()
    informar(gl.glGetError() == 0, "glGetError == 0 tras liberar")

    # fallback sin MSAA con un driver que no lo admite
    gl2 = abrir(ShimSinMSAA)
    gl2.glBindVertexArray(gl2.glGenVertexArrays(1))
    esc3 = o.Escena3D(gl2, W, H, 4)
    m = esc3.subir_malla(plano(0.8))
    esc3.comenzar()
    esc3.dibujar_malla(m, o.Escena3D.matriz_modelo(), "weave")
    img = leer_textura(gl2, esc3.terminar())
    informar(esc3.muestras == 0 and cobertura(img) > 0.05 and gl2.glGetError() == 0,
             "sin renderbuffers multimuestra: cae a sin MSAA, dibuja y no deja error GL")
    esc3.liberar()


# ---------------------------------------------------------------------------------------
# j) alambre y rayos X
# ---------------------------------------------------------------------------------------
def prueba_j(gl):
    print("\n[j] materiales de alambre")
    res = {}
    for mat in ("cian", "alambre", "rayosx"):
        b = Banco(gl)
        img = b.pintar(0.0, model="torus", material=mat)
        res[mat] = img
        informar(b.restaurado, "%s: estado GL restaurado" % mat)
        informar(gl.glGetError() == 0, "%s: glGetError == 0" % mat)
        guardar("j_%s.png" % mat, img[..., :3], np.repeat(img[..., 3:4], 3, axis=2))
        b.liberar()
    cob = {k: cobertura(v) for k, v in res.items()}
    print("  cobertura: " + ", ".join("%s %.1f%%" % (k, 100 * v) for k, v in cob.items()))
    informar(0.01 < cob["alambre"] < 0.8 * cob["cian"], "alambre: solo lineas (cobertura bastante menor que la solida)")
    informar(cob["rayosx"] > cob["alambre"] * 1.2, "rayosx: se ven tambien las aristas de atras (mas lineas que alambre)")
    verde = res["alambre"][..., 1].astype(int)[res["alambre"][..., 3] > 0]
    informar(len(verde) > 0 and verde.mean() > 80, "alambre: color cian-verdoso visible")


# ---------------------------------------------------------------------------------------
# i) rendimiento informativo
# ---------------------------------------------------------------------------------------
def prueba_i(gl):
    import decks_object as o
    print("\n[i] tiempos informativos (Mesa en el PC; NO extrapolables a la Pi 4)")
    print("  " + gl.descripcion)
    for nombre in MODELOS:
        t0 = time.perf_counter()
        d = o.cargar_obj(o.ruta_modelo(nombre))
        t = (time.perf_counter() - t0) * 1000
        print("  analisis %-13s %5d vertices %5d triangulos: %6.1f ms" % (nombre, d.n_vertices, d.triangulos, t))
    for muestras in (4, 0):
        b = Banco(gl, muestras)
        b.pintar(0.0, model="trefoil_knot")
        gl.glFinish()
        n = 30
        t0 = time.perf_counter()
        for k in range(n):
            b.pintar(k * 0.04, model="trefoil_knot", spin=1.0)
        gl.glFinish()
        print("  fotograma completo trefoil_knot (4800 triangulos), MSAA %d: %.1f ms (incluye lectura a CPU de la prueba)"
              % (muestras, (time.perf_counter() - t0) / n * 1000))
        b.liberar()
    t0 = time.perf_counter()
    b = Banco(gl)
    b.pintar(0.0, model="supershape")
    b.pintar(0.0, model="torus")
    gl.glFinish()
    print("  cambio de modelo (analisis + subida + primer dibujo): %.1f ms" % ((time.perf_counter() - t0) * 1000))
    b.liberar()
    informar(gl.glGetError() == 0, "glGetError == 0")


PRUEBAS = dict(a=prueba_a, b=prueba_b, c=prueba_c, d=prueba_d, e=prueba_e, f=prueba_f, g=prueba_g, h=prueba_h,
               i=prueba_i, j=prueba_j)


def main():
    global SALIDA
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=SALIDA, help="directorio de los PNG")
    ap.add_argument("--solo", default=",".join(PRUEBAS), help="pruebas a ejecutar, p. ej. a,c,g")
    args = ap.parse_args()
    SALIDA = args.salida
    os.makedirs(SALIDA, exist_ok=True)
    gl = abrir()
    glshim.instalar_shaderbang()
    print("GL: " + gl.descripcion)
    for k in args.solo.split(","):
        PRUEBAS[k.strip()](gl)
    print("\n%s: %d fallos" % ("TODO OK" if not fallos else "HAY FALLOS", len(fallos)))
    for f in fallos:
        print("  - " + f)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
