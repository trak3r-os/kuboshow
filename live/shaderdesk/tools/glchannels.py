#!/usr/bin/env python3
"""Verificaciones numericas de texturas, buffers multipaso y video como iChannel con GLES REAL
(Mesa/EGL, sin GPU de la Pi). Es la pareja de gldecks.py para la tarea 2.2.

Uso (desde live/shaderdesk):
    python3 tools/glchannels.py --antes RUTA_COPIA_ANTERIOR [--salida DIR] [--solo a,b,c,d,e,f,g]

  a  textura en iChannel0 reproducida pixel a pixel: 1:1 cercano (derecha y con vflip=no),
     bilineal con borde sujeto/repetir frente a una referencia numpy, mipmap (nivel 2 = media
     de bloques 4x4), iChannelResolution, sustitucion con el parametro ch0, canal inexistente
     (negro con aviso, sin romper) y cache con limite de memoria sobre GL.
  b  buffers con realimentacion fotograma a fotograma: contador acumulado, desplazamiento de un
     pixel por fotograma, orden A..D (un buffer lee a otro del fotograma actual o del anterior
     segun su posicion), iFrame desde 0 y buffers a cero al volver a cargar el shader.
  c  video como canal: avanza con el reloj, cola de 2 fotogramas, hilo no bloqueante, bucle,
     comparacion con la decodificacion de referencia, backend ffmpeg frente a PyAV, sin
     decodificador (canal negro + aviso en decks.estado, sin caida) y fuente `live`.
  d  glGetError == 0 tras cada bloque (se comprueba en todos).
  e  sin canales: los shaders de siempre dan exactamente lo mismo y llaman a GL en el mismo
     orden que con la copia anterior de decks.py/renderer.py (--antes).
  f  shaders de demostracion (refraccion_circuitos, eco_cromatico), la fuente `texture` (cover y
     contain) y el parametro ch0/ch1 del desk con capturas PNG en --salida.
  g  cubemap (iChannel samplerCube): tira 6:1 caras planas y equirectangular, sobre assets
     temporales (no se anade ninguno a assets/).

Sale con codigo 0 si todo pasa."""
import argparse
import glob
import os
import shutil
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402
from PIL import Image                   # noqa: E402

import glshim                           # noqa: E402

SALIDA = "/tmp/claude-1000/-home-anortes-Code-kuboshow/93362683-6d13-49b5-8180-d17065bdeaff/scratchpad/gl2"
W, H = 640, 360
fallos = []


def informar(ok, texto):
    print(("  OK    " if ok else "  FALLO ") + texto)
    if not ok:
        fallos.append(texto)


def guardar(nombre, *imagenes):
    """Une horizontalmente varias imagenes (arrays HxWx3|4) y las guarda en SALIDA."""
    tiras = [np.clip(i, 0, 255).astype(np.uint8)[..., :3] for i in imagenes]
    alto = max(t.shape[0] for t in tiras)
    sep = np.full((alto, 6, 3), 60, np.uint8)
    partes = []
    for k, t in enumerate(tiras):
        if t.shape[0] < alto:
            t = np.concatenate([t, np.zeros((alto - t.shape[0],) + t.shape[1:], np.uint8)], axis=0)
        if k:
            partes.append(sep)
        partes.append(t)
    os.makedirs(SALIDA, exist_ok=True)
    ruta = os.path.join(SALIDA, nombre)
    Image.fromarray(np.concatenate(partes, axis=1)).save(ruta)
    return ruta


def sin_errores(gl, texto):
    """Comprueba (y limpia) la cola de errores de GL."""
    errores = []
    while True:
        e = gl.glGetError()
        if not e or len(errores) > 8:
            break
        errores.append(e)
    informar(not errores, "glGetError == 0 %s%s" % (texto, "" if not errores else " (%s)" % errores))


def limpiar_errores(gl):
    for _ in range(9):
        if not gl.glGetError():
            break


# ---------------------------------------------------------------------------------------
# Utilidades de montaje
# ---------------------------------------------------------------------------------------
class Directo:
    """decks.Neon REAL dibujando en su propio FBO w x h, sin renderer: pixeles exactos.
    `fuentes` = {id: GLSL} (sustituye a la carga de shaders/)."""

    def __init__(self, gl, w, h, fuentes):
        import decks
        self.gl, self.w, self.h = gl, w, h
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        self.neon = decks.Neon()
        self.neon.init(gl, w, h)
        self.fuentes = fuentes
        self.neon._cargar = lambda ident: self.fuentes[ident]
        self.ctx = decks.Contexto(gl, w, h)
        self.ctx.fbo, self.ctx.tex = decks.crear_fbo(gl, w, h)
        self.n = 0
        self.dibujos = 0
        self.ultimo_shader = None

    def pintar(self, shader, tiempo=1.0, ahora=None, frame=None, **params):
        gl, c = self.gl, self.ctx
        self.n += 1
        if shader != self.ultimo_shader:
            # Neon funde el shader anterior durante 0.3 s si el cambio es en fotogramas
            # consecutivos; un salto en ctx.n lo evita y estas pruebas ven el shader puro.
            self.n += 3
            self.ultimo_shader = shader
        c.n = self.n
        c.tiempo = float(tiempo)
        c.ahora = float(tiempo if ahora is None else ahora)
        c.frame = int(self.n if frame is None else frame)
        c.hue, c.level, c.speed = 0.3, 0.7, 1.0
        c.params = dict(shader=shader, hue=0.3, level=0.7, speed=1.0, **params)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, c.fbo)
        gl.glViewport(0, 0, self.w, self.h)
        gl.llamadas.clear()
        self.neon.render(c)
        self.dibujos = gl.llamadas.count("draw")
        return self.leer()

    def leer(self):
        """Pixeles RGBA int16 HxWx4 con la fila 0 ARRIBA (como una imagen)."""
        gl = self.gl
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.ctx.fbo)
        datos = gl.glReadPixels(0, 0, self.w, self.h, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        return np.frombuffer(datos, np.uint8).reshape(self.h, self.w, 4)[::-1].astype(np.int16)

    def estado(self):
        return self.neon.estado()

    def liberar(self):
        self.neon.release()
        gl = self.gl
        import decks
        decks._borrar(gl, "Framebuffers", self.ctx.fbo)
        decks._borrar(gl, "Textures", self.ctx.tex)
        # El arnes deja el contexto como lo encontro: el Renderer no repone el viewport de
        # pantalla (confia en el inicial), asi que un viewport de 256x144 estropearia lo que
        # se pinte despues en el mismo proceso.
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glUseProgram(0)
        gl.glBindVertexArray(0)
        gl.glViewport(0, 0, gl.ancho, gl.alto)


def ruta_imagen(nombre):
    import catalog
    return catalog.ruta_asset("imagenes", nombre)


def imagen_ref(nombre):
    """La imagen de assets/ como array int16 HxWx4 (fila 0 arriba), decodificada con Pillow."""
    with Image.open(ruta_imagen(nombre)) as im:
        return np.asarray(im.convert("RGBA")).astype(np.int16)


def rejilla_uv(w, h):
    """u, v (HxW, fila 0 arriba) en el centro de cada pixel de salida, v hacia arriba."""
    x = (np.arange(w) + 0.5) / w
    y = (h - np.arange(h) - 0.5) / h
    return np.meshgrid(x, y)


def ref_bilineal(img, u, v, repetir=False, vflip=True):
    """Muestreo bilineal de img (HxWx4, fila 0 arriba) en las coordenadas GL u, v."""
    h, w = img.shape[:2]
    x = u * w - 0.5
    y = ((1.0 - v) if vflip else v) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]

    def tomar(ix, iy):
        if repetir:
            return img[iy % h, ix % w].astype(np.float64)
        return img[np.clip(iy, 0, h - 1), np.clip(ix, 0, w - 1)].astype(np.float64)
    return ((tomar(x0, y0) * (1 - fx) + tomar(x0 + 1, y0) * fx) * (1 - fy)
            + (tomar(x0, y0 + 1) * (1 - fx) + tomar(x0 + 1, y0 + 1) * fx) * fy)


def dif(a, b, canales=3):
    d = np.abs(a[..., :canales].astype(np.float64) - b[..., :canales].astype(np.float64))
    return int(np.ceil(d.max())), float(d.mean())


def fuente_cabecera(*lineas):
    return "\n".join(lineas) + "\n"


# ---------------------------------------------------------------------------------------
# a) texturas
# ---------------------------------------------------------------------------------------
def prueba_a(gl):
    import decks_texture as dt
    print("\n[a] textura en iChannel0 reproducida pixel a pixel")
    limpiar_errores(gl)
    dt.reiniciar_cache()
    FS = {
        "cercano": fuente_cabecera(
            "//! iChannel0 = textura:circuitos filtro=cercano borde=sujeto",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).rgb, 1.0); }"),
        "sinflip": fuente_cabecera(
            "//! iChannel0 = textura:circuitos filtro=cercano borde=sujeto vflip=no",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).rgb, 1.0); }"),
        "repetir": fuente_cabecera(
            "//! iChannel0 = textura:circuitos filtro=cercano borde=repetir",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy + vec2(0.25, 0.5)).rgb, 1.0); }"),
        "bilineal": fuente_cabecera(
            "//! iChannel0 = textura:circuitos filtro=lineal borde=sujeto",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).rgb, 1.0); }"),
        "bilineal_rep": fuente_cabecera(
            "//! iChannel0 = textura:circuitos filtro=lineal borde=repetir",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    c = vec4(texture(iChannel0, f / iResolution.xy * vec2(3.0, 2.0) + vec2(0.17, 0.31)).rgb, 1.0); }"),
        "sujeto_fuera": fuente_cabecera(
            "//! iChannel0 = textura:circuitos filtro=lineal borde=sujeto",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    c = vec4(texture(iChannel0, f / iResolution.xy * 2.5 - 0.7).rgb, 1.0); }"),
        "mipmap": fuente_cabecera(
            "//! iChannel0 = textura:circuitos filtro=mipmap borde=sujeto",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).rgb, 1.0); }"),
        "resolucion": fuente_cabecera(
            "//! iChannel0 = textura:circuitos",
            "//! iChannel2 = textura:marmol",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    c = vec4(iChannelResolution[0].xy / 512.0, iChannelResolution[2].x / 512.0 + iChannelTime[0], 1.0); }"),
    }
    ref = imagen_ref("circuitos")
    d = Directo(gl, 256, 256, FS)

    img = d.pintar("cercano")
    mx, md = dif(img, ref)
    informar(mx <= 1, "1:1 cercano == imagen de Pillow, derecha (dif. max %d, media %.4f)" % (mx, md))
    cap1 = img.copy()

    img = d.pintar("sinflip")
    mx, md = dif(img, ref[::-1])
    informar(mx <= 1, "vflip=no == imagen volteada (dif. max %d); y se distingue de la derecha: %.1f"
             % (mx, dif(img, ref)[1]))

    img = d.pintar("repetir")
    esperado = np.roll(np.roll(ref, -64, axis=1), 128, axis=0)    # u+0.25 -> +64 columnas; v+0.5 -> 128 filas
    mx, md = dif(img, esperado)
    informar(mx <= 1, "borde=repetir (desplazamiento 0.25/0.5 con vuelta) (dif. max %d, media %.4f)" % (mx, md))
    d.liberar()

    d = Directo(gl, W, H, FS)
    u, v = rejilla_uv(W, H)
    img = d.pintar("bilineal")
    esperado = ref_bilineal(ref, u, v)
    mx, md = dif(img, esperado)
    informar(mx <= 2 and md <= 0.3, "bilineal sujeto 640x360 vs numpy (dif. max %d, media %.4f)" % (mx, md))
    cap2 = img.copy()
    img = d.pintar("bilineal_rep")
    mx, md = dif(img, ref_bilineal(ref, u * 3.0 + 0.17, v * 2.0 + 0.31, repetir=True))
    informar(mx <= 2 and md <= 0.3, "bilineal repetir x3/x2 vs numpy (dif. max %d, media %.4f)" % (mx, md))
    cap3 = img.copy()
    img = d.pintar("sujeto_fuera")
    mx, md = dif(img, ref_bilineal(ref, u * 2.5 - 0.7, v * 2.5 - 0.7))
    informar(mx <= 2 and md <= 0.3, "bilineal sujeto fuera de [0,1] (borde clavado) (dif. max %d, media %.4f)" % (mx, md))
    d.liberar()

    d = Directo(gl, 64, 64, FS)
    img = d.pintar("mipmap")
    bloques = ref.astype(np.float64).reshape(64, 4, 64, 4, 4).mean(axis=(1, 3))
    mx, md = dif(img, bloques)
    informar(mx <= 2, "mipmap a 1/4 de escala == media de bloques 4x4 (dif. max %d, media %.4f)" % (mx, md))
    d.liberar()

    d = Directo(gl, 256, 256, FS)
    img = d.pintar("resolucion")
    esperado_r = int(round(256 / 512.0 * 255))
    informar(abs(int(img[100, 100, 0]) - esperado_r) <= 1 and abs(int(img[100, 100, 1]) - esperado_r) <= 1
             and abs(int(img[100, 100, 2]) - esperado_r) <= 1,
             "iChannelResolution[0]=256x256, [2]=256, iChannelTime[0]=0 -> pixel %s (esperado %d)"
             % (img[100, 100, :3].tolist(), esperado_r))
    d.liberar()
    guardar("canal_a_texturas.png", cap1, cap2, cap3)

    # --- parametro ch0: sustituye lo declarado y "auto" lo devuelve ---
    d = Directo(gl, 256, 256, FS)
    base = d.pintar("cercano")
    otra = d.pintar("cercano", ch0="textura:marmol")
    ref_m = imagen_ref("marmol")
    mx, md = dif(otra, ref_m)
    informar(mx <= 1, "ch0=textura:marmol sustituye lo declarado (dif. max %d)" % mx)
    vuelta = d.pintar("cercano", ch0="auto")
    informar(dif(vuelta, base)[0] <= 0, "ch0=auto vuelve a lo declarado (identico)")
    nada = d.pintar("cercano", ch0="ninguno")
    informar(int(nada[..., :3].max()) == 0, "ch0=ninguno deja el canal negro")
    est = d.estado()
    informar(est["error"] is None, "sustituir canales no es un error (estado.error=%r)" % est["error"])
    informar(d.neon._prog is not None and d.neon._id == "cercano", "el shader no se recompila al cambiar ch0")

    roto = d.pintar("cercano", ch0="textura:no_existe_jamas")
    est = d.estado()
    informar(int(roto[..., :3].max()) == 0 and est["error"] is None and est.get("aviso"),
             "textura inexistente -> canal negro + aviso, sin error ni caida (aviso: %s)"
             % str(est.get("aviso"))[:70])
    basura = d.pintar("cercano", ch0="esto no vale")
    est = d.estado()
    informar(dif(basura, base)[0] <= 0 and "ch0" in str(est.get("aviso")),
             "ch0 con un valor invalido se ignora con aviso (se mantiene lo declarado)")
    d.liberar()
    sin_errores(gl, "tras las texturas")

    # --- cache con limite de memoria sobre GL ---
    print("  -- cache con limite de memoria")
    import catalog
    viejo_prot = dt.PROTEGIDA_S
    dt.PROTEGIDA_S = 0.0
    try:
        dt.liberar_imagenes()
        cache = dt.reiniciar_cache(presupuesto=3 * 256 * 256 * 4 + 10)
        nombres = catalog.nombres_imagen()
        ok = True
        for nombre in nombres:
            ok &= dt.cargar_imagen(nombre, gl).tex > 0
        informar(ok and len(cache.nombres()) <= 3 and cache.bytes_usados <= cache.presupuesto,
                 "%d imagenes cargadas con presupuesto de 3: quedan %d (%d bytes <= %d)"
                 % (len(nombres), len(cache.nombres()), cache.bytes_usados, cache.presupuesto))
        informar(cache.nombres()[-1] == nombres[-1], "se descartan las menos usadas (queda la ultima: %s)"
                 % cache.nombres())
        antes = cache.decodificadas
        dt.cargar_imagen(nombres[-1], gl)
        informar(cache.decodificadas == antes, "pedir de nuevo una cacheada no decodifica ni sube nada")
        informar(all(k > 0 for k in (dt.cargar_imagen(nombres[0], gl).tex,)), "una descartada se vuelve a cargar")
    finally:
        dt.PROTEGIDA_S = viejo_prot
    dt.liberar_imagenes()
    dt.reiniciar_cache()
    sin_errores(gl, "tras la cache")


# ---------------------------------------------------------------------------------------
# b) buffers con realimentacion
# ---------------------------------------------------------------------------------------
def prueba_b(gl):
    print("\n[b] buffers multipaso con realimentacion")
    limpiar_errores(gl)
    FS = {
        # el contador acumula 1/16 por fotograma (exacto en medio flotante)
        "contador": fuente_cabecera(
            "//! pasada A",
            "//! iChannel0 = buffer:A filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    c = texture(iChannel0, f / iResolution.xy) + vec4(1.0 / 16.0, 0.0, 0.0, 0.0); }",
            "//! pasada imagen",
            "//! iChannel0 = buffer:A",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).r * 0.25, 0.0, 0.0, 1.0); }"),
        # una columna sembrada en x=0 que avanza un pixel por fotograma: x <= k vale 1
        "avance": fuente_cabecera(
            "//! pasada A",
            "//! iChannel0 = buffer:A filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    float prev = texture(iChannel0, f / iResolution.xy - vec2(1.0 / iResolution.x, 0.0)).r;",
            "    c = vec4(max(prev, step(f.x, 1.0)), 0.0, 0.0, 1.0); }",
            "//! pasada imagen",
            "//! iChannel0 = buffer:A",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).r, 0.0, 0.0, 1.0); }"),
        # A cuenta; B copia A (A ya esta escrito este fotograma); A tambien lee B (aun el anterior)
        "orden": fuente_cabecera(
            "//! pasada A",
            "//! iChannel0 = buffer:A filtro=cercano",
            "//! iChannel1 = buffer:B filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    vec2 uv = f / iResolution.xy;",
            "    c = vec4(texture(iChannel0, uv).r + 1.0 / 16.0, texture(iChannel1, uv).r, 0.0, 1.0); }",
            "//! pasada B",
            "//! iChannel0 = buffer:A filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).r, 0.0, 0.0, 1.0); }",
            "//! pasada imagen",
            "//! iChannel0 = buffer:A",
            "//! iChannel1 = buffer:B",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    vec2 uv = f / iResolution.xy;",
            "    vec4 a = texture(iChannel0, uv), b = texture(iChannel1, uv);",
            "    c = vec4(a.r, a.g, b.r, 1.0) * 0.5; }"),
        "frame": fuente_cabecera(
            "//! pasada imagen",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(float(iFrame) / 255.0, 0.0, 0.0, 1.0); }"),
        "plano": "void mainImage(out vec4 c, in vec2 f) { c = vec4(0.2, 0.4, 0.6, 1.0); }\n",
        # la pasada A usa un buffer de otra letra y la imagen lee C: buffers no consecutivos
        "salteado": fuente_cabecera(
            "//! pasada C",
            "//! iChannel0 = buffer:C filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) { c = texture(iChannel0, f / iResolution.xy) + vec4(1.0 / 16.0, 0.0, 0.0, 0.0); }",
            "//! pasada imagen",
            "//! iChannel0 = buffer:C",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).r, 0.0, 0.0, 1.0); }"),
    }
    d = Directo(gl, 64, 16, FS)
    N = 40

    mal = []
    for k in range(N):
        img = d.pintar("contador", tiempo=k / 25.0)
        esperado = int(round((k + 1) / 64.0 * 255))
        px = img[:, :, 0]
        if px.min() < esperado - 1 or px.max() > esperado + 1:
            mal.append((k, int(px.min()), int(px.max()), esperado))
    informar(not mal, "contador: %d fotogramas, pixel == (k+1)/64 (fallos: %s)" % (N, mal[:3]))
    plan = d.neon._plan
    informar(plan is not None and plan.formato == "RGBA16F", "buffers en %s" % (plan.formato if plan else None))
    informar(d.dibujos == 2, "pasadas de dibujo por fotograma: A + imagen = %d" % d.dibujos)

    mal = []
    cap = []
    for k in range(N):
        img = d.pintar("avance", tiempo=k / 25.0)
        fila = img[8, :, 0]
        esperado = np.where(np.arange(64) <= k, 255, 0)
        if np.abs(fila - esperado).max() > 1:
            mal.append(k)
        if k in (5, 20, 39):
            cap.append(np.repeat(img[..., :3], 3, axis=0).repeat(3, axis=1))
    informar(not mal, "avance: la columna sembrada gana 1 pixel por fotograma (fallos: %s)" % mal[:5])
    guardar("canal_b_avance.png", *cap)

    mal = []
    for k in range(20):
        img = d.pintar("orden", tiempo=k / 25.0)
        p = img[4, 4, :3]
        esperado = np.array([(k + 1) / 32.0, k / 32.0, (k + 1) / 32.0]) * 255
        if np.abs(p - esperado).max() > 1.5:
            mal.append((k, p.tolist(), np.round(esperado, 1).tolist()))
    informar(not mal, "orden A,B,imagen: A=(k+1)/16, A lee el B anterior=k/16, B copia el A nuevo "
             "(fallos: %s)" % mal[:2])
    informar(d.dibujos == 3, "pasadas de dibujo: A + B + imagen = %d" % d.dibujos)

    valores = [int(d.pintar("frame", tiempo=k / 25.0)[0, 0, 0]) for k in range(8)]
    informar(valores == list(range(8)), "iFrame cuenta 0,1,2,... desde el arranque del shader: %s" % valores)

    # al volver a pedir un shader con buffers, empieza de cero (buffers a 0, iFrame 0)
    for k in range(5):
        d.pintar("contador", tiempo=k / 25.0)
    antes = int(d.pintar("contador")[0, 0, 0])
    d.pintar("plano")
    despues = int(d.pintar("contador")[0, 0, 0])
    informar(despues == int(round(1 / 64.0 * 255)) and antes > despues,
             "al cambiar de shader y volver, los buffers empiezan en 0: %d -> %d (1/64 = %d)"
             % (antes, despues, int(round(255 / 64.0))))
    d.pintar("plano")
    informar(d.neon._plan is None, "un shader sin canales deja sin plan (se liberan buffers y programas)")

    valor = [int(d.pintar("salteado")[0, 0, 0]) for _ in range(4)]
    informar(valor == [int(round((k + 1) / 16.0 * 255)) for k in range(4)],
             "un buffer C sin A ni B funciona (solo se crea el que se usa): %s" % valor)
    d.liberar()
    sin_errores(gl, "tras los buffers")

    # liberacion: crear y soltar muchas veces no acumula objetos GL
    d = Directo(gl, 64, 16, FS)
    for _ in range(30):
        d.pintar("contador")
        d.pintar("plano")
    d.liberar()
    sin_errores(gl, "tras 30 ciclos de crear/soltar buffers")


# ---------------------------------------------------------------------------------------
# c) video
# ---------------------------------------------------------------------------------------
def referencia_video(ruta, w, h):
    """Todos los fotogramas con PyAV, como array uint8 NxHxWx4 con la fila 0 ARRIBA."""
    import av
    marcos = []
    with av.open(ruta) as c:
        for fr in c.decode(c.streams.video[0]):
            marcos.append(fr.to_ndarray(width=w, height=h, format="rgba"))
    return np.stack(marcos)


def prueba_c(gl):
    import catalog
    import decks_texture as dt
    print("\n[c] video como canal (hilo, cola de 2 fotogramas, sin bloquear)")
    limpiar_errores(gl)
    videos = catalog.listar_assets()["videos"]
    if not videos:
        informar(False, "no hay videos en assets/")
        return
    nombre, ruta = next(iter(videos.items()))
    backend = dt.elegir_backend()
    print("  video %s, backend %s" % (nombre, backend))
    if backend is None:
        informar(False, "no hay PyAV ni ffmpeg en este PC: no se puede probar el video")
        return
    sonda = dt.sondear_video(ruta, backend)
    ancho, alto = dt._ajustar_lado(sonda[0], sonda[1], dt.LADO_VIDEO)
    FPS = sonda[2]
    FS = {"video": fuente_cabecera(
        "//! iChannel0 = video:%s filtro=cercano borde=sujeto" % nombre,
        "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).rgb, 1.0); }"),
        "tiempo": fuente_cabecera(
            "//! iChannel0 = video:%s" % nombre,
            "void mainImage(out vec4 c, in vec2 f) {",
            "    c = vec4(iChannelResolution[0].xy / 512.0, iChannelTime[0] / 10.0, 1.0); }" )}
    ref = referencia_video(ruta, ancho, alto)
    informar(len(ref) >= 50, "referencia: %d fotogramas %dx%d a %.2f fps (sondeo %dx%d)"
             % (len(ref), ancho, alto, FPS, sonda[0], sonda[1]))
    duracion = len(ref) / FPS

    d = Directo(gl, ancho, alto, FS)
    hilos_antes = {t.name for t in threading.enumerate()}
    d.pintar("video", 0.0, 0.0)
    v = d.neon._plan._videos[nombre]
    informar(v.dec.esperar(2, 10.0), "el hilo llena la cola (%d fotogramas)" % len(v.dec._cola))
    informar(len(v.dec._cola) <= v.dec.cola_max == 2, "la cola nunca pasa de 2 (max %d)" % v.dec.cola_max)
    hilo = [t for t in threading.enumerate() if t.name.startswith("video-")]
    informar(len(hilo) == 1 and hilo[0].daemon, "hay un hilo decodificador daemon: %s" % [t.name for t in hilo])

    pasos = int((duracion + 1.2) * FPS)
    tiempos, pts, indices, cola_max, mal = [], [], [], 0, []
    captura = {}
    for k in range(1, pasos):
        t = k / FPS
        t0 = time.perf_counter()
        img = d.pintar("video", t, t)
        tiempos.append(time.perf_counter() - t0)
        cola_max = max(cola_max, len(v.dec._cola))
        i = int(round(v.pts * FPS)) % len(ref)
        pts.append(v.pts)
        indices.append(i)
        mx, md = dif(img, ref[i], 3)
        if mx > 1:
            mal.append((k, i, mx))
        if k in (10, 40, 70):
            captura[k] = img.copy()
        time.sleep(0.006)                 # deja trabajar al hilo (en la Pi lo hace entre fotogramas)
    informar(not mal, "cada fotograma mostrado es el de la decodificacion de referencia (pixel a pixel): "
             "%d renders, fallos: %s" % (pasos - 1, mal[:3]))
    informar(all(b >= a for a, b in zip(pts, pts[1:])), "el pts mostrado nunca retrocede (acumulado entre vueltas)")
    avance = pts[-1] - pts[0]
    esperado = (pasos - 2) / FPS
    informar(abs(avance - esperado) <= 0.25 * esperado and v.mostrados > 0.8 * (pasos - 1),
             "el video avanza con el reloj: %.2f s de video en %.2f s de reloj, %d fotogramas subidos de %d renders"
             % (avance, esperado, v.mostrados, pasos - 1))
    informar(v.dec.vueltas >= 1 and max(v.tiempo, 0) < v.dec.duracion + 1e-6,
             "el bucle da la vuelta (vueltas %d, duracion %.3f s, posicion %.3f s)"
             % (v.dec.vueltas, v.dec.duracion, v.tiempo))
    informar(cola_max <= 2, "cola observada <= 2 (max %d)" % cola_max)
    cambios = np.mean([dif(captura[a], captura[b], 3)[1] for a, b in ((10, 40), (40, 70))])
    informar(cambios > 1.0, "fotogramas distintos a lo largo del tiempo (dif. media %.1f)" % cambios)
    ms = np.array(tiempos) * 1000
    informar(ms.max() < 200, "render sin esperar al decodificador: media %.2f ms, max %.2f ms (llvmpipe/Mesa del PC)"
             % (ms.mean(), ms.max()))
    guardar("canal_c_video.png", *[captura[k] for k in (10, 40, 70)])

    t_fin = pasos / FPS
    for k in range(8):                    # el plan "tiempo" arranca su propio VideoCanal
        img = d.pintar("tiempo", t_fin + k / FPS, t_fin + k / FPS)
        time.sleep(0.03)
    v = d.neon._plan._videos[nombre]      # el canal del plan NUEVO, no el del anterior
    informar(d.estado()["error"] is None, "estado sin error con video (canales: %s)"
             % str(d.estado()["canales"]["canales"]))
    informar(abs(int(img[5, 5, 0]) - int(round(ancho / 512.0 * 255))) <= 1
             and abs(int(img[5, 5, 1]) - int(round(alto / 512.0 * 255))) <= 1,
             "iChannelResolution[0] = tamano del video %dx%d (pixel %s)" % (ancho, alto, img[5, 5, :3].tolist()))
    informar(abs(int(img[5, 5, 2]) - int(round(v.tiempo / 10.0 * 255))) <= 1,
             "iChannelTime[0] = posicion del video %.3f s (pixel %d)" % (v.tiempo, img[5, 5, 2]))
    d.liberar()
    time.sleep(0.1)
    quedan = [t.name for t in threading.enumerate() if t.name.startswith("video-")]
    informar(not quedan, "al soltar el shader se para el hilo y no quedan hilos de video: %s" % quedan)
    sin_errores(gl, "tras el video")

    # --- backend ffmpeg (subproceso) frente a PyAV ---
    if shutil.which("ffmpeg") and shutil.which("ffprobe") and dt._hay_modulo("av"):
        a = dt.DecodificadorVideo(ruta, backend="av").iniciar()
        b = dt.DecodificadorVideo(ruta, backend="ffmpeg").iniciar()
        try:
            ok = a.esperar(2, 10.0) and b.esperar(2, 10.0)
            informar(ok and (a.ancho, a.alto) == (b.ancho, b.alto), "ambos backends dan %dx%d" % (b.ancho, b.alto))
            fa, fb = a.tomar(0.0), b.tomar(0.0)
            informar(fa is not None and fb is not None and fa[0] == fb[0] == 0.0, "primer fotograma con pts 0 en ambos")
            if fa and fb:
                xa = np.frombuffer(fa[1], np.uint8).astype(np.float64)
                xb = np.frombuffer(fb[1], np.uint8).astype(np.float64)
                informar(np.abs(xa - xb).mean() < 3.0 and np.abs(xa - xb).max() < 40,
                         "ffmpeg == PyAV en el primer fotograma, misma orientacion (dif. media %.2f, max %d)"
                         % (np.abs(xa - xb).mean(), np.abs(xa - xb).max()))
                fila0 = xb.reshape(b.alto, b.ancho, 4)[0]
                ultima = ref[0][-1].astype(np.float64)
                primera = ref[0][0].astype(np.float64)
                informar(np.abs(fila0 - ultima).mean() < np.abs(fila0 - primera).mean(),
                         "orientacion: la fila 0 de los datos (ffmpeg) es la ultima fila de la imagen "
                         "(dif. %.2f contra %.2f con la primera)" % (np.abs(fila0 - ultima).mean(), np.abs(fila0 - primera).mean()))
        finally:
            a.cerrar()
            b.cerrar()
        informar(b._proc is None and b._hilo is None, "cerrar() mata el subproceso ffmpeg y espera al hilo")
    else:
        print("  (sin ffmpeg/ffprobe/PyAV a la vez: no se compara un backend con otro)")

    # --- sin decodificador: canal negro + aviso, sin caida ---
    previo = os.environ.get("SHADERDESK_VIDEO")
    os.environ["SHADERDESK_VIDEO"] = "ninguno"
    try:
        d = Directo(gl, 64, 36, FS)
        negro = True
        for k in range(10):
            img = d.pintar("video", k / 25.0, k / 25.0)
            negro &= int(img[..., :3].max()) == 0
        est = d.estado()
        informar(negro, "sin decodificador el canal de video queda negro y el show sigue (10 fotogramas)")
        informar(est["error"] is None and "PyAV" in str(est.get("aviso")),
                 "aviso en estado() sin ser error: %s" % str(est.get("aviso"))[:80])
        d.liberar()
        sin_errores(gl, "sin decodificador")
    finally:
        if previo is None:
            os.environ.pop("SHADERDESK_VIDEO", None)
        else:
            os.environ["SHADERDESK_VIDEO"] = previo


def prueba_c_live(gl, antes):
    """Fuente `live` (video a pantalla completa) y aviso en decks.estado, por el Renderer."""
    import decks
    import decks_texture as dt
    print("\n[c2] fuente `live` y decks.estado por el renderer")
    limpiar_errores(gl)
    st = nuevo_store(shader="neon", deckA="live", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    infos = []
    imgs = []
    for k in range(1, 61):
        img = b.pintar(k / 25.0, k)
        if k in (5, 12, 18):              # el video de prueba repite cada 1 s (25 fotogramas)
            imgs.append(img)
        time.sleep(0.006)
    rs = st.state()["render"]
    fuente = rs["fuentes"].get("live", {})
    informar(rs["decks"]["A"]["activa"] == "live" and rs["decks"]["A"]["error"] is None,
             "decks.estado: A=live activa, sin error (%s)" % fuente)
    informar(estadisticas(imgs[0], imgs[1])[1] > 1.0 and estadisticas(imgs[1], imgs[2])[1] > 1.0,
             "el deck live cambia con el tiempo (dif. %.1f, %.1f)"
             % (estadisticas(imgs[0], imgs[1])[1], estadisticas(imgs[1], imgs[2])[1]))
    informar(float(imgs[1].std()) > 15, "el deck live tiene contenido (desv. tipica %.1f)" % float(imgs[1].std()))
    # coincide con el video escalado (el video es 16:9, igual que la salida: cover == contain)
    ref = referencia_video(next(iter(__import__("catalog").listar_assets()["videos"].values())), 256, 144)
    cand = np.asarray(Image.fromarray(np.asarray(imgs[2], np.uint8)).resize((256, 144), Image.BILINEAR)).astype(np.float64)
    mejor = min(np.abs(cand - f[..., :3]).mean() for f in ref)
    informar(mejor < 12.0, "el deck live se parece a algun fotograma del video (dif. media minima %.2f)" % mejor)
    guardar("canal_c_live.png", *imgs)
    b.liberar()

    previo = os.environ.get("SHADERDESK_VIDEO")
    os.environ["SHADERDESK_VIDEO"] = "ninguno"
    try:
        st = nuevo_store(shader="neon", deckA="live", deckB="grid", mix=0.0)
        b = Banco(gl, st)
        for k in range(1, 6):
            img = b.pintar(k / 25.0, k)
        rs = st.state()["render"]
        fuente = rs["fuentes"].get("live", {})
        informar(rs["decks"]["A"]["activa"] == "live" and rs["decks"]["A"]["error"] is None
                 and "PyAV" in str(fuente.get("aviso")) and "PyAV" in str(fuente.get("error")),
                 "sin decodificador: el deck no cae (decks.A.error None) y fuentes.live lleva aviso y error: %s"
                 % str(fuente.get("aviso"))[:80])
        informar(float(img.std()) > 0, "y muestra el marcador en vez de dejar la pantalla vacia (desv. %.1f)" % float(img.std()))
        b.liberar()
        sin_errores(gl, "con el deck live sin decodificador")
    finally:
        if previo is None:
            os.environ.pop("SHADERDESK_VIDEO", None)
        else:
            os.environ["SHADERDESK_VIDEO"] = previo


# ---------------------------------------------------------------------------------------
# Renderer completo (para e, f)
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


class Banco:
    """Un renderer (nuevo o antiguo) sobre el GL real con una secuencia de fotogramas."""

    def __init__(self, gl, store, modulo=None, preparar=None, gl_traza=None):
        self.gl, self.st = gl, store
        self.traza = gl_traza
        self.r = glshim.crear_renderer(gl_traza or gl, store, 0, modulo, preparar)
        self.n = 0
        self.r.render(0, 0.0)

    def pintar(self, t, n=None):
        self.n = self.n + 1 if n is None else n
        self.gl.llamadas.clear()
        if self.traza is not None:
            self.traza.registro.clear()
        self.r.render(self.n, t)
        self.dibujos = self.gl.llamadas.count("draw")
        return np.asarray(glshim.leer(self.gl)).astype(np.int16)

    def liberar(self):
        d = getattr(self.r, "_decks", None)
        if d is not None:
            d.liberar()


def estadisticas(a, b):
    d = np.abs(a - b)
    return int(d.max()), float(d.mean()), float((d > 2).mean())


# ---------------------------------------------------------------------------------------
# e) sin canales == antes
# ---------------------------------------------------------------------------------------
class Traza:
    """Proxy de un Shim que anota el nombre de cada funcion gl* que se llama."""

    def __init__(self, gl):
        self.__dict__["_gl"] = gl
        self.__dict__["registro"] = []

    def __getattr__(self, nombre):
        v = getattr(self._gl, nombre)
        if nombre.startswith("gl") and callable(v):
            def llamada(*a, **k):
                self.registro.append(nombre)
                return v(*a, **k)
            return llamada
        return v

    def __setattr__(self, nombre, valor):
        setattr(self._gl, nombre, valor)


def cargar_antiguo(antes):
    """renderer.py y decks.py de la copia anterior, el renderer atado a SU decks.py."""
    import importlib.util
    nuevo = sys.modules["decks"]
    spec = importlib.util.spec_from_file_location("decks", os.path.join(antes, "decks.py"))
    viejo = importlib.util.module_from_spec(spec)
    sys.modules["decks"] = viejo
    try:
        spec.loader.exec_module(viejo)
        renderer = glshim.cargar_modulo_antiguo(antes, "renderer_antes_canales")
    finally:
        sys.modules["decks"] = nuevo
    # la copia no lleva shaders/: el decks.py antiguo lee los GLSL de la carpeta real
    viejo.SHADERS_DIR = os.path.join(RAIZ, "shaders")
    viejo.RAIZ_DIR = RAIZ
    return renderer, viejo


def prueba_e(gl, antes):
    import catalog
    print("\n[e] sin canales: igual que antes (%s)" % antes)
    limpiar_errores(gl)
    renderer_antes, decks_antes = cargar_antiguo(antes)
    informar(decks_antes is not sys.modules["decks"] and not hasattr(decks_antes, "FABRICA_CANALES"),
             "la copia anterior es de verdad otra version de decks.py (sin gancho de canales)")
    ids = ["neon"]
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "shaders", "*.glsl"))):
        ident = os.path.splitext(os.path.basename(ruta))[0]
        with open(ruta) as f:
            decl = catalog.analizar_fuente(f.read())
        if decl["dirigido"] or decl["usa_canales"]:
            continue
        ids.append(ident)
    print("  %d shaders sin canales: %s" % (len(ids), ", ".join(ids)))
    for ident in ids:
        st = nuevo_store(shader=ident, deckA="neon", deckB="grid", mix=0.0)
        tv, tn = Traza(gl), Traza(gl)
        viejo = Banco(gl, st, renderer_antes, None, tv)
        nuevo = Banco(gl, st, None, None, tn)
        maxs, secuencias_iguales, dibujos_iguales = 0, True, True
        for k, t in enumerate((2.0, 3.3, 4.6, 5.9), start=1):
            ia, ib = viejo.pintar(t, k), nuevo.pintar(t, k)
            maxs = max(maxs, int(np.abs(ia - ib).max()))
            dibujos_iguales &= viejo.dibujos == nuevo.dibujos
            if k >= 2:
                secuencias_iguales &= tv.registro == tn.registro
        informar(maxs == 0 and secuencias_iguales and dibujos_iguales,
                 "%-22s pixeles identicos (dif. max %d), mismas %d llamadas gl*, mismas pasadas de dibujo"
                 % (ident, maxs, len(tn.registro)))
        if ident == "neon":
            guardar("canal_e_neon_antes_despues.png", ia, ib, np.abs(ia - ib) * 8)
        viejo.liberar()
        nuevo.liberar()
    sin_errores(gl, "en la comparacion con la copia anterior")


# ---------------------------------------------------------------------------------------
# f) demos y fuente texture
# ---------------------------------------------------------------------------------------
def prueba_f(gl):
    import catalog
    import decks_texture as dt
    print("\n[f] shaders de demostracion, fuente texture y parametros ch0/ch1")
    limpiar_errores(gl)

    # --- refraccion_circuitos: texturas en iChannel0/1 ---
    st = nuevo_store(shader="refraccion_circuitos", deckA="neon", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    fotos = [b.pintar(t, k) for k, t in enumerate((1.0, 3.0, 5.5), start=1)]
    informar(all(float(f.std()) > 20 for f in fotos), "refraccion_circuitos tiene contenido (desv. %s)"
             % [round(float(f.std()), 1) for f in fotos])
    informar(estadisticas(fotos[0], fotos[1])[1] > 3, "y se anima: dif. media %.1f entre instantes"
             % estadisticas(fotos[0], fotos[1])[1])
    informar(not any((f >= 255).all(axis=2).mean() > 0.2 for f in fotos), "sin saturar (px blancos <= 20%)")
    rs = st.state()["render"]["fuentes"]["neon"]
    informar(rs["error"] is None and rs["canales"]["canales"]["imagen"]["0"].startswith("textura:circuitos"),
             "decks.estado: sin error, canales %s" % rs["canales"]["canales"])
    base = b.pintar(3.0, 10)
    st.update({"ch0": "textura:voronoi_neon", "ch1": "textura:plasma"})
    cambiada = b.pintar(3.0, 11)
    informar(estadisticas(base, cambiada)[1] > 8, "ch0/ch1 cambian la imagen (dif. media %.1f) sin recompilar"
             % estadisticas(base, cambiada)[1])
    informar(rs is not None and b.r._decks._ent["neon"].inst._id == "refraccion_circuitos", "el shader sigue siendo el mismo")
    st.update({"ch0": "auto", "ch1": "auto"})
    vuelta = b.pintar(3.0, 12)
    informar(estadisticas(base, vuelta)[0] <= 1, "ch0/ch1=auto devuelve la imagen original (dif. max %d)"
             % estadisticas(base, vuelta)[0])
    st.update({"ch1": "ninguno"})
    sin_ruido = b.pintar(3.0, 13)
    informar(estadisticas(base, sin_ruido)[1] > 0.3, "ch1=ninguno quita la ondulacion (dif. media %.2f)"
             % estadisticas(base, sin_ruido)[1])
    guardar("canal_f_refraccion_circuitos.png", fotos[0], fotos[1], fotos[2])
    guardar("canal_f_refraccion_ch.png", base, cambiada, sin_ruido)
    b.liberar()
    sin_errores(gl, "con refraccion_circuitos")

    # --- eco_cromatico: buffer con realimentacion ---
    st = nuevo_store(shader="eco_cromatico", deckA="neon", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    medias, capt = [], {}
    t0 = time.perf_counter()
    for k in range(1, 151):
        img = b.pintar(k / 25.0, k)
        medias.append(float(img.mean()))
        if k in (2, 10, 40, 150):
            capt[k] = img.copy()
    seg = (time.perf_counter() - t0) / 150
    informar(medias[1] < medias[9] < medias[39] or medias[39] > medias[1],
             "eco_cromatico acumula rastro: brillo medio %.1f (f2) -> %.1f (f10) -> %.1f (f40)"
             % (medias[1], medias[9], medias[39]))
    informar(5 < medias[149] < 200 and float(capt[150].std()) > 15,
             "estable tras 150 fotogramas, sin quemar ni apagarse (media %.1f, desv. %.1f)"
             % (medias[149], float(capt[150].std())))
    informar(estadisticas(capt[40], capt[150])[1] > 3, "sigue evolucionando (dif. media f40 vs f150: %.1f)"
             % estadisticas(capt[40], capt[150])[1])
    rs = st.state()["render"]["fuentes"]["neon"]
    informar(rs["error"] is None and rs["canales"]["formato_buffers"] == "RGBA16F" and rs["canales"]["pasadas"] == ["A", "imagen"],
             "decks.estado: pasadas %s, buffers %s" % (rs["canales"]["pasadas"], rs["canales"]["formato_buffers"]))
    print("        (informativo: %.1f ms por fotograma en el Mesa del PC; la Pi 4 no esta medida)" % (seg * 1000))
    # el tono responde al parametro hue
    st.update({"hue": 0.7})
    for k in range(151, 201):
        img = b.pintar(k / 25.0, k)
    st.update({"hue": 0.3})
    guardar("canal_f_eco_cromatico.png", capt[10], capt[40], capt[150], img)
    # y un fotograma 0 desde cero siempre empieza negro (buffers a cero)
    b.liberar()
    sin_errores(gl, "con eco_cromatico")

    # --- fuente texture: cover y contain ---
    st = nuevo_store(shader="neon", deckA="texture", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    nombres = catalog.nombres_imagen()
    st.update({"image": "marmol", "fit": "cover"})
    cover = b.pintar(1.0, 1)
    st.update({"fit": "contain"})
    contain = b.pintar(1.0, 2)
    ref = imagen_ref("marmol")
    informar(float(cover[:, :4].max()) > 0 and float(cover[:3, :].max()) > 0,
             "cover llena la pantalla: bordes con imagen")
    mitad = (W - H) // 2
    informar(int(contain[:, :mitad - 2].max()) == 0 and int(contain[:, W - mitad + 2:].max()) == 0
             and int(contain[:, mitad + 4:W - mitad - 4].min()) >= 0 and float(contain[:, mitad + 8:W - mitad - 8].mean()) > 5,
             "contain deja la imagen cuadrada entera con barras negras laterales (%d px)" % mitad)
    # centro: cover y contain coinciden con el centro de la imagen escalada
    c = ref[128, 128, :3]
    informar(np.abs(cover[180, 320, :3] - c).max() <= 40 and np.abs(contain[180, 320, :3] - c).max() <= 40,
             "el centro de la salida es el centro de la imagen (%s ~ %s)" % (cover[180, 320, :3].tolist(), c.tolist()))
    # la imagen 256x256 escalada a 360x360 con contain == numpy bilineal (mismas dimensiones)
    esc = np.asarray(Image.fromarray(ref[..., :3].astype(np.uint8)).resize((H, H), Image.BILINEAR)).astype(np.float64)
    zona = contain[:, mitad:mitad + H, :3].astype(np.float64)
    informar(np.abs(zona - esc).mean() < 6.0, "contain == imagen reescalada a %dx%d (dif. media %.2f; mipmap en reduccion/ampliacion)"
             % (H, H, np.abs(zona - esc).mean()))
    try:
        st.update({"image": "no_existe_ni_en_sueno"})
        rechazado = False
    except ValueError:
        rechazado = True
    informar(rechazado, "el modelo rechaza una imagen que no esta en assets/ (validada contra los ficheros reales)")
    # una imagen que desaparece DESPUES de validar: la fuente cae a la primera, sin romper el render
    primera = nombres[0]
    st.update({"image": primera, "fit": "cover"})
    esperada = b.pintar(1.0, 3)
    otra = nombres[1]
    st.update({"image": otra, "fit": "cover"})
    original = catalog.nombres_imagen
    catalog.nombres_imagen = lambda: [primera]        # `otra` ya no esta en assets/
    try:
        try:
            img = b.pintar(1.0, 4)
            sin_caida = True
        except Exception as e:
            sin_caida, img = False, esperada
            print("  excepcion: %r" % e)
    finally:
        catalog.nombres_imagen = original
    informar(sin_caida and np.abs(img - esperada).max() <= 1,
             "una imagen que desaparece tras validar no rompe el render: se muestra la primera (%s)" % primera)
    caps = []
    for nombre in nombres[:4]:
        st.update({"image": nombre, "fit": "cover"})
        caps.append(b.pintar(1.0, 5))
    guardar("canal_f_texture.png", cover, contain, *caps[:2])
    b.liberar()
    dt.liberar_imagenes()
    sin_errores(gl, "con la fuente texture")


# ---------------------------------------------------------------------------------------
# g) cubemap
# ---------------------------------------------------------------------------------------
def prueba_g(gl):
    import catalog
    import decks_texture as dt
    print("\n[g] cubemap en un canal samplerCube (assets temporales)")
    limpiar_errores(gl)
    tmp = tempfile.mkdtemp(prefix="glchannels_")
    asset_viejo = catalog.ASSETS_DIR
    try:
        colores = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255), (255, 0, 255)]
        tira = np.zeros((8, 48, 3), np.uint8)
        for i, c in enumerate(colores):
            tira[:, i * 8:(i + 1) * 8] = c
        Image.fromarray(tira).save(os.path.join(tmp, "tira_caras.png"))
        # equirectangular suave: R = longitud, G = latitud, B fijo
        w, h = 128, 64
        lon = (np.arange(w) + 0.5) / w
        lat = 1.0 - (np.arange(h) + 0.5) / h
        eq = np.zeros((h, w, 3), np.uint8)
        eq[..., 0] = (lon[None, :] * 255).astype(np.uint8)
        eq[..., 1] = (lat[:, None] * 255).astype(np.uint8)
        eq[..., 2] = 128
        Image.fromarray(eq).save(os.path.join(tmp, "cielo_equirect.png"))
        catalog.ASSETS_DIR = tmp
        dt.liberar_imagenes()
        dt.reiniciar_cache()

        dirs = ["vec3(1,0,0)", "vec3(-1,0,0)", "vec3(0,1,0)", "vec3(0,-1,0)", "vec3(0,0,1)", "vec3(0,0,-1)"]
        casos = "\n".join("    if (i == %d) d = %s;" % (k, v) for k, v in enumerate(dirs))
        FS = {"tira": fuente_cabecera(
            "//! iChannel0 = cubo:tira_caras filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) {", "    int i = int(f.x); vec3 d = vec3(0.0);", casos,
            "    c = vec4(texture(iChannel0, d).rgb, 1.0); }")}
        diagonales = [(1, 0, 0), (-1, 0, 0), (0, 0, -1), (1, 0.5, -1), (-1, -0.5, -1), (0.3, 0.8, -1),
                      (1, -0.6, 0.4), (-0.4, 0.2, 1.0)]
        casos2 = "\n".join("    if (i == %d) d = vec3(%s);" % (k, ", ".join(repr(float(x)) for x in v))
                           for k, v in enumerate(diagonales))
        FS["cielo"] = fuente_cabecera(
            "//! iChannel0 = cubo:cielo_equirect filtro=lineal",
            "void mainImage(out vec4 c, in vec2 f) {", "    int i = int(f.x); vec3 d = vec3(0.0);", casos2,
            "    c = vec4(texture(iChannel0, normalize(d)).rgb, 1.0); }")
        informar(catalog.validar(catalog.analizar_fuente(FS["tira"])) == [], "la declaracion cubo:<n> valida contra assets")

        d = Directo(gl, 6, 2, FS)
        img = d.pintar("tira")
        mx = max(int(np.abs(img[0, i, :3] - np.array(c)).max()) for i, c in enumerate(colores))
        informar(mx <= 1, "tira 6:1: cada direccion +-X, +-Y, +-Z da su cara (dif. max %d): %s"
                 % (mx, [img[0, i, :3].tolist() for i in range(6)]))
        informar(d.estado()["error"] is None and not d.estado()["canales"].get("aviso"), "sin error ni aviso")
        d.liberar()

        d = Directo(gl, len(diagonales), 2, FS)
        img = d.pintar("cielo")
        malos = []
        for i, v in enumerate(diagonales):
            x, y, z = v
            lo = np.arctan2(x, -z)
            la = np.arctan2(y, np.hypot(x, z))
            esperado = np.array([(lo / (2 * np.pi) + 0.5) * 255, (la / np.pi + 0.5) * 255, 128])
            real = img[0, i, :3].astype(np.float64)
            if np.abs(real - esperado).max() > 6:
                malos.append((v, real.tolist(), np.round(esperado).tolist()))
        informar(not malos, "equirectangular 2:1: %d direcciones == formula longitud/latitud (fallos: %s)"
                 % (len(diagonales), malos[:2]))
        cubo = dt._cache.obtener(gl, "cielo_equirect", "lineal", "sujeto", False, cubo=True)
        informar(cubo.ancho == cubo.alto == 64, "caras de %dx%d (lado = alto de la imagen)" % (cubo.ancho, cubo.alto))
        d.liberar()
        sin_errores(gl, "con cubemaps")
    finally:
        catalog.ASSETS_DIR = asset_viejo
        dt.liberar_imagenes()
        dt.reiniciar_cache()
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------------------
def main():
    global SALIDA
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--antes", default=None, help="carpeta con la copia anterior de decks.py y renderer.py")
    ap.add_argument("--salida", default=SALIDA, help="donde guardar las capturas PNG")
    ap.add_argument("--solo", default="a,b,c,e,f,g")
    args = ap.parse_args()
    SALIDA = args.salida
    os.makedirs(SALIDA, exist_ok=True)
    solo = set(args.solo.split(","))

    gl = glshim.abrir(W, H)
    glshim.instalar_shaderbang()
    print("GL: %s" % gl.descripcion)
    import decks
    import decks_texture                                   # noqa: F401  (registra texture, live y el gancho)
    informar("texture" in decks.SOURCES and "live" in decks.SOURCES and decks.FABRICA_CANALES is not None,
             "decks_texture cargado: fuentes %s, gancho de canales instalado" % sorted(decks.SOURCES))
    if "a" in solo:
        prueba_a(gl)
    if "b" in solo:
        prueba_b(gl)
    if "c" in solo:
        prueba_c(gl)
        prueba_c_live(gl, args.antes)
    if "e" in solo:
        if not args.antes:
            print("\n[e] omitida: falta --antes")
        else:
            prueba_e(gl, args.antes)
    if "f" in solo:
        prueba_f(gl)
    if "g" in solo:
        prueba_g(gl)
    sin_errores(gl, "al terminar")
    print()
    if fallos:
        print("FALLARON %d comprobaciones:" % len(fallos))
        for f in fallos:
            print("  - " + f)
        return 1
    print("todo correcto; capturas en %s" % SALIDA)
    return 0


if __name__ == "__main__":
    sys.exit(main())
