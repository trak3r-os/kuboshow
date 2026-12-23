#!/usr/bin/env python3
"""Numeric checks of textures, multipass buffers and video as iChannel with GLES REAL
(Mesa/EGL, no Pi GPU). It is the pair of gldecks.py for task 2.2.

Usage (from live/shaderdesk):
    python3 tools/glchannels.py --antes RUTA_COPIA_ANTERIOR [--salida DIR] [--solo a,b,c,d,e,f,g]

  a  texture in iChannel0 reproduced pixel by pixel: 1:1 near (right and with vflip=no),
     bilinear with edge clamp/repeat against a numpy reference, mipmap (level 2 = average
     of 4x4 blocks), iChannelResolution, substitution with the ch0 parameter, non-existent
     channel (black with warning, no crash) and cache with memory limit over GL.
  b  buffers with frame-to-frame feedback: accumulated counter, displacement of one
     pixel per frame, order A..D (a buffer reads another from the current or previous
     frame according to its position), iFrame from 0 and buffers to zero when reloading the shader.
  c  video as channel: advances with the clock, queue of 2 frames, non-blocking thread, loop,
     comparison with the reference decoding, ffmpeg backend against PyAV, no
     decoder (black channel + warning in decks.estado, no crash) and `live` source.
  d  glGetError == 0 after each block (checked in all).
  e  no channels: the usual shaders give exactly the same and call GL in the same
     order as with the previous copy of decks.py/renderer.py (--antes).
  f  demo shaders (refraccion_circuitos, eco_cromatico), the `texture` source (cover and
     contain) and the desk's ch0/ch1 parameter with PNG captures in --salida.
  g  cubemap (iChannel samplerCube): throws 6:1 flat faces and equirectangular, over temporary assets
     (none added to assets/).

Exits with code 0 if everything passes."""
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

SALIDA = os.path.join(tempfile.gettempdir(), "kuboshow_glchannels")
W, H = 640, 360
fallos = []


def informar(ok, texto):
    print(("  OK    " if ok else "  FALLO ") + texto)
    if not ok:
        fallos.append(texto)


def guardar(nombre, *imagenes):
    """Horizontally combines several images (arrays HxWx3|4) and saves them in OUTPUT."""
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
    """Checks (and clears) the GL error queue."""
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
# Assembly utilities
# ---------------------------------------------------------------------------------------
class Directo:
    """decks.Neon REAL drawing in its own FBO w x h, no renderer: exact pixels.
    `fuentes` = {id: GLSL} (replaces shader loading/)."""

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
            # Neon fades the previous shader for 0.3 s if the change is in frames
            # consecutive; a jump in ctx.n avoids it and these tests see the pure shader.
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
        """RGBA int16 HxWx4 pixels with row 0 UP (like an image)."""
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
        # The harness leaves the context as it found it: the Renderer does not restore the viewport of
        # screen (trust the initial), so a viewport of 256x144 would break it
        # is painted later in the same process.
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glUseProgram(0)
        gl.glBindVertexArray(0)
        gl.glViewport(0, 0, gl.ancho, gl.alto)


def ruta_imagen(nombre):
    import catalog
    return catalog.ruta_asset("imagenes", nombre)


def imagen_ref(nombre):
    """The image of assets/ as an int16 HxWx4 array (row 0 at the top), decoded with Pillow."""
    with Image.open(ruta_imagen(nombre)) as im:
        return np.asarray(im.convert("RGBA")).astype(np.int16)


def rejilla_uv(w, h):
    """u, v (HxW, row 0 at top) at the center of each output pixel, v upwards."""
    x = (np.arange(w) + 0.5) / w
    y = (h - np.arange(h) - 0.5) / h
    return np.meshgrid(x, y)


def ref_bilineal(img, u, v, repetir=False, vflip=True):
    """Bilinear sampling of img (HxWx4, row 0 at top) at GL coordinates u, v."""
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
    print("\n[a] texture in iChannel0 reproduced pixel by pixel")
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
    informar(mx <= 1, "1:1 close == Pillow image, right (max diff %d, mean %.4f)" % (mx, md))
    cap1 = img.copy()

    img = d.pintar("sinflip")
    mx, md = dif(img, ref[::-1])
    informar(mx <= 1, "vflip=no == flipped image (max diff %d); and it differs from the right: %.1f"
             % (mx, dif(img, ref)[1]))

    img = d.pintar("repetir")
    esperado = np.roll(np.roll(ref, -64, axis=1), 128, axis=0)    # u+0.25 -> +64 columnas; v+0.5 -> 128 filas
    mx, md = dif(img, esperado)
    informar(mx <= 1, "border=repeat (shift 0.25/0.5 with wrap) (max diff %d, avg %.4f)" % (mx, md))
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
    informar(mx <= 2 and md <= 0.3, "bilinear subject out of [0,1] (clamped edge) (max diff %d, mean %.4f)" % (mx, md))
    d.liberar()

    d = Directo(gl, 64, 64, FS)
    img = d.pintar("mipmap")
    bloques = ref.astype(np.float64).reshape(64, 4, 64, 4, 4).mean(axis=(1, 3))
    mx, md = dif(img, bloques)
    informar(mx <= 2, "mipmap to 1/4 scale == average of 4x4 blocks (max diff %d, average %.4f)" % (mx, md))
    d.liberar()

    d = Directo(gl, 256, 256, FS)
    img = d.pintar("resolucion")
    esperado_r = int(round(256 / 512.0 * 255))
    informar(abs(int(img[100, 100, 0]) - esperado_r) <= 1 and abs(int(img[100, 100, 1]) - esperado_r) <= 1
             and abs(int(img[100, 100, 2]) - esperado_r) <= 1,
             "iChannelResolution[0]=256x256, [2]=256, iChannelTime[0]=0 -> pixel %s (expected %d)"
             % (img[100, 100, :3].tolist(), esperado_r))
    d.liberar()
    guardar("canal_a_texturas.png", cap1, cap2, cap3)

    # --- parameter ch0: replaces the declared value and returns "auto" ---
    d = Directo(gl, 256, 256, FS)
    base = d.pintar("cercano")
    otra = d.pintar("cercano", ch0="textura:marmol")
    ref_m = imagen_ref("marmol")
    mx, md = dif(otra, ref_m)
    informar(mx <= 1, "ch0=textura:marmol replaces the declared (max diff %d)" % mx)
    vuelta = d.pintar("cercano", ch0="auto")
    informar(dif(vuelta, base)[0] <= 0, "ch0=auto reverts to the declared (identical)")
    nada = d.pintar("cercano", ch0="ninguno")
    informar(int(nada[..., :3].max()) == 0, "ch0=none leaves the channel black")
    est = d.estado()
    informar(est["error"] is None, "replacing channels is not an error (state.error=%r)" % est["error"])
    informar(d.neon._prog is not None and d.neon._id == "cercano", "the shader does not recompile when changing ch0")

    roto = d.pintar("cercano", ch0="textura:no_existe_jamas")
    est = d.estado()
    informar(int(roto[..., :3].max()) == 0 and est["error"] is None and est.get("aviso"),
             "non-existent texture -> black channel + warning, no error or crash (warning: %s)"
             % str(est.get("aviso"))[:70])
    basura = d.pintar("cercano", ch0="esto no vale")
    est = d.estado()
    informar(dif(basura, base)[0] <= 0 and "ch0" in str(est.get("aviso")),
             "ch0 with an invalid value is ignored with a warning (the declared value is kept)")
    d.liberar()
    sin_errores(gl, "after the textures")

    # --- cache with memory limit over GL ---
    print("  -- cache with memory limit")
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
                 "%d images loaded with budget of 3: remaining %d (%d bytes <= %d)"
                 % (len(nombres), len(cache.nombres()), cache.bytes_usados, cache.presupuesto))
        informar(cache.nombres()[-1] == nombres[-1], "the least used are discarded (the last one remains: %s)"
                 % cache.nombres())
        antes = cache.decodificadas
        dt.cargar_imagen(nombres[-1], gl)
        informar(cache.decodificadas == antes, "requesting a cached one does not decode or upload anything")
        informar(all(k > 0 for k in (dt.cargar_imagen(nombres[0], gl).tex,)), "a discarded one is reloaded")
    finally:
        dt.PROTEGIDA_S = viejo_prot
    dt.liberar_imagenes()
    dt.reiniciar_cache()
    sin_errores(gl, "after the cache")


# ---------------------------------------------------------------------------------------
# b) buffers with feedback
# ---------------------------------------------------------------------------------------
def prueba_b(gl):
    print("\n[b] multipass buffers with feedback")
    limpiar_errores(gl)
    FS = {
        # the counter accumulates 1/16 per frame (exact in the middle of the float)
        "contador": fuente_cabecera(
            "//! pasada A",
            "//! iChannel0 = buffer:A filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    c = texture(iChannel0, f / iResolution.xy) + vec4(1.0 / 16.0, 0.0, 0.0, 0.0); }",
            "//! pasada imagen",
            "//! iChannel0 = buffer:A",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).r * 0.25, 0.0, 0.0, 1.0); }"),
        # a column sown at x=0 that advances one pixel per frame: x <= k is 1
        "avance": fuente_cabecera(
            "//! pasada A",
            "//! iChannel0 = buffer:A filtro=cercano",
            "void mainImage(out vec4 c, in vec2 f) {",
            "    float prev = texture(iChannel0, f / iResolution.xy - vec2(1.0 / iResolution.x, 0.0)).r;",
            "    c = vec4(max(prev, step(f.x, 1.0)), 0.0, 0.0, 1.0); }",
            "//! pasada imagen",
            "//! iChannel0 = buffer:A",
            "void mainImage(out vec4 c, in vec2 f) { c = vec4(texture(iChannel0, f / iResolution.xy).r, 0.0, 0.0, 1.0); }"),
        # A counts; B copies A (A is already written this frame); A also reads B (still the previous one)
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
        # the pass A uses a buffer of another letter and the image reads C: non-consecutive buffers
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
    informar(not mal, "counter: %d frames, pixel == (k+1)/64 (failures: %s)" % (N, mal[:3]))
    plan = d.neon._plan
    informar(plan is not None and plan.formato == "RGBA16F", "buffers en %s" % (plan.formato if plan else None))
    informar(d.dibujos == 2, "draw passes per frame: A + image = %d" % d.dibujos)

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
    informar(not mal, "advance: the seeded column gains 1 pixel per frame (failures: %s)" % mal[:5])
    guardar("canal_b_avance.png", *cap)

    mal = []
    for k in range(20):
        img = d.pintar("orden", tiempo=k / 25.0)
        p = img[4, 4, :3]
        esperado = np.array([(k + 1) / 32.0, k / 32.0, (k + 1) / 32.0]) * 255
        if np.abs(p - esperado).max() > 1.5:
            mal.append((k, p.tolist(), np.round(esperado, 1).tolist()))
    informar(not mal, "order A,B,image: A=(k+1)/16, A reads the previous B=k/16, B copies the new A "
             "(fallos: %s)" % mal[:2])
    informar(d.dibujos == 3, "draw passes: A + B + image = %d" % d.dibujos)

    valores = [int(d.pintar("frame", tiempo=k / 25.0)[0, 0, 0]) for k in range(8)]
    informar(valores == list(range(8)), "iFrame counts 0,1,2,... from the shader startup: %s" % valores)

    # when requesting a shader with buffers again, it starts from zero (buffers to 0, iFrame 0)
    for k in range(5):
        d.pintar("contador", tiempo=k / 25.0)
    antes = int(d.pintar("contador")[0, 0, 0])
    d.pintar("plano")
    despues = int(d.pintar("contador")[0, 0, 0])
    informar(despues == int(round(1 / 64.0 * 255)) and antes > despues,
             "when changing and returning to shader, buffers start at 0: %d -> %d (1/64 = %d)"
             % (antes, despues, int(round(255 / 64.0))))
    d.pintar("plano")
    informar(d.neon._plan is None, "a shader without channels leaves without plan (buffers and programs are released)")

    valor = [int(d.pintar("salteado")[0, 0, 0]) for _ in range(4)]
    informar(valor == [int(round((k + 1) / 16.0 * 255)) for k in range(4)],
             "a buffer C without A or B works (only the one used is created): %s" % valor)
    d.liberar()
    sin_errores(gl, "after the buffers")

    # release: creating and releasing many times does not accumulate GL objects
    d = Directo(gl, 64, 16, FS)
    for _ in range(30):
        d.pintar("contador")
        d.pintar("plano")
    d.liberar()
    sin_errores(gl, "after 30 cycles of create/release buffers")


# ---------------------------------------------------------------------------------------
# c) video
# ---------------------------------------------------------------------------------------
def referencia_video(ruta, w, h):
    """All frames with PyAV, as uint8 NxHxWx4 array with row 0 UP."""
    import av
    marcos = []
    with av.open(ruta) as c:
        for fr in c.decode(c.streams.video[0]):
            marcos.append(fr.to_ndarray(width=w, height=h, format="rgba"))
    return np.stack(marcos)


def prueba_c(gl):
    import catalog
    import decks_texture as dt
    print("\n[c] video as channel (thread, 2-frame queue, non-blocking)")
    limpiar_errores(gl)
    videos = catalog.listar_assets()["videos"]
    if not videos:
        informar(False, "no videos in assets/")
        return
    nombre, ruta = next(iter(videos.items()))
    backend = dt.elegir_backend()
    print("  video %s, backend %s" % (nombre, backend))
    if backend is None:
        informar(False, "no PyAV or ffmpeg on this PC: cannot test video")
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
    informar(len(ref) >= 50, "reference: %d frames %dx%d at %.2f fps (probe %dx%d)"
             % (len(ref), ancho, alto, FPS, sonda[0], sonda[1]))
    duracion = len(ref) / FPS

    d = Directo(gl, ancho, alto, FS)
    hilos_antes = {t.name for t in threading.enumerate()}
    d.pintar("video", 0.0, 0.0)
    v = d.neon._plan._videos[nombre]
    informar(v.dec.esperar(2, 10.0), "the thread fills the queue (%d frames)" % len(v.dec._cola))
    informar(len(v.dec._cola) <= v.dec.cola_max == dt.COLA_VIDEO_FICHERO, "the queue is bounded (max %d)" % v.dec.cola_max)
    hilo = [t for t in threading.enumerate() if t.name.startswith("video-")]
    informar(len(hilo) == 1 and hilo[0].daemon, "there is a daemon decoder thread: %s" % [t.name for t in hilo])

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
        time.sleep(0.006)                 # lets the thread work (on the Pi it does it between frames)
    informar(not mal, "each frame shown is the reference decoding frame (pixel to pixel): "
             "%d renders, failures: %s" % (pasos - 1, mal[:3]))
    informar(all(b >= a for a, b in zip(pts, pts[1:])), "the displayed pts never goes back (accumulated between loops)")
    avance = pts[-1] - pts[0]
    esperado = (pasos - 2) / FPS
    informar(abs(avance - esperado) <= 0.25 * esperado and v.mostrados > 0.8 * (pasos - 1),
             "video advances with the clock: %.2f s of video in %.2f s of clock, %d frames uploaded from %d renders"
             % (avance, esperado, v.mostrados, pasos - 1))
    informar(v.dec.vueltas >= 1 and max(v.tiempo, 0) < v.dec.duracion + 1e-6,
             "the loop wraps around (loops %d, duration %.3f s, position %.3f s)"
             % (v.dec.vueltas, v.dec.duracion, v.tiempo))
    informar(cola_max <= dt.COLA_VIDEO_FICHERO, "observed queue within bounds (max %d)" % cola_max)
    cambios = np.mean([dif(captura[a], captura[b], 3)[1] for a, b in ((10, 40), (40, 70))])
    informar(cambios > 1.0, "different frames over time (mean diff. %.1f)" % cambios)
    ms = np.array(tiempos) * 1000
    informar(ms.max() < 200, "render without waiting for the decoder: avg. %.2f ms, max %.2f ms (llvmpipe/Mesa on PC)"
             % (ms.mean(), ms.max()))
    guardar("canal_c_video.png", *[captura[k] for k in (10, 40, 70)])

    t_fin = pasos / FPS
    for k in range(8):                    # the "time" plan starts its own VideoChannel
        img = d.pintar("tiempo", t_fin + k / FPS, t_fin + k / FPS)
        time.sleep(0.03)
    v = d.neon._plan._videos[nombre]      # the channel of the NEW plan, not the previous one
    informar(d.estado()["error"] is None, "status without error with video (channels: %s)"
             % str(d.estado()["canales"]["canales"]))
    informar(abs(int(img[5, 5, 0]) - int(round(ancho / 512.0 * 255))) <= 1
             and abs(int(img[5, 5, 1]) - int(round(alto / 512.0 * 255))) <= 1,
             "iChannelResolution[0] = video size %dx%d (pixel %s)" % (ancho, alto, img[5, 5, :3].tolist()))
    informar(abs(int(img[5, 5, 2]) - int(round(v.tiempo / 10.0 * 255))) <= 1,
             "iChannelTime[0] = video position %.3f s (pixel %d)" % (v.tiempo, img[5, 5, 2]))
    d.liberar()
    time.sleep(0.1)
    quedan = [t.name for t in threading.enumerate() if t.name.startswith("video-")]
    informar(not quedan, "when releasing the shader, the thread stops and no video threads remain: %s" % quedan)
    sin_errores(gl, "after the video")

    # --- backend ffmpeg (subproceso) frente a PyAV ---
    if shutil.which("ffmpeg") and shutil.which("ffprobe") and dt._hay_modulo("av"):
        a = dt.DecodificadorVideo(ruta, backend="av").iniciar()
        b = dt.DecodificadorVideo(ruta, backend="ffmpeg").iniciar()
        try:
            ok = a.esperar(2, 10.0) and b.esperar(2, 10.0)
            informar(ok and (a.ancho, a.alto) == (b.ancho, b.alto), "ambos backends dan %dx%d" % (b.ancho, b.alto))
            fa, fb = a.tomar(0.0), b.tomar(0.0)
            informar(fa is not None and fb is not None and fa[0] == fb[0] == 0.0, "first frame with pts 0 in both")
            if fa and fb:
                xa = np.frombuffer(fa[1], np.uint8).astype(np.float64)
                xb = np.frombuffer(fb[1], np.uint8).astype(np.float64)
                informar(np.abs(xa - xb).mean() < 3.0 and np.abs(xa - xb).max() < 40,
                         "ffmpeg == PyAV in the first frame, same orientation (mean diff. %.2f, max %d)"
                         % (np.abs(xa - xb).mean(), np.abs(xa - xb).max()))
                fila0 = xb.reshape(b.alto, b.ancho, 4)[0]
                ultima = ref[0][-1].astype(np.float64)
                primera = ref[0][0].astype(np.float64)
                informar(np.abs(fila0 - ultima).mean() < np.abs(fila0 - primera).mean(),
                         "orientation: row 0 of the data (ffmpeg) is the last row of the image "
                         "(diff. %.2f against %.2f with the first)" % (np.abs(fila0 - ultima).mean(), np.abs(fila0 - primera).mean()))
        finally:
            a.cerrar()
            b.cerrar()
        informar(b._proc is None and b._hilo is None, "close() kills the ffmpeg subprocess and waits for the thread")
    else:
        print("  (without ffmpeg/ffprobe/PyAV at the same time: no backend is compared with another)")

    # --- no decoder: black channel + warning, no crash ---
    previo = os.environ.get("SHADERDESK_VIDEO")
    os.environ["SHADERDESK_VIDEO"] = "ninguno"
    try:
        d = Directo(gl, 64, 36, FS)
        negro = True
        for k in range(10):
            img = d.pintar("video", k / 25.0, k / 25.0)
            negro &= int(img[..., :3].max()) == 0
        est = d.estado()
        informar(negro, "without decoder the video channel turns black and the show continues (10 frames)")
        informar(est["error"] is None and "PyAV" in str(est.get("aviso")),
                 "warning in state() without being an error: %s" % str(est.get("aviso"))[:80])
        d.liberar()
        sin_errores(gl, "no decoder")
    finally:
        if previo is None:
            os.environ.pop("SHADERDESK_VIDEO", None)
        else:
            os.environ["SHADERDESK_VIDEO"] = previo


def prueba_c_live(gl, antes):
    """Source `live` (full-screen video) and notice in decks.estado, by the Renderer."""
    import decks
    import decks_texture as dt
    print("\n[c2] `live` source and decks.estado by the renderer")
    limpiar_errores(gl)
    st = nuevo_store(shader="neon", deckA="live", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    infos = []
    imgs = []
    for k in range(1, 61):
        img = b.pintar(k / 25.0, k)
        if k in (5, 12, 18):              # the test video repeats every 1 s (25 frames)
            imgs.append(img)
        time.sleep(0.006)
    rs = st.state()["render"]
    fuente = rs["fuentes"].get("live", {})
    informar(rs["decks"]["A"]["activa"] == "live" and rs["decks"]["A"]["error"] is None,
             "decks.estado: A=live active, no error (%s)" % fuente)
    informar(estadisticas(imgs[0], imgs[1])[1] > 1.0 and estadisticas(imgs[1], imgs[2])[1] > 1.0,
             "the live deck changes over time (diff. %.1f, %.1f)"
             % (estadisticas(imgs[0], imgs[1])[1], estadisticas(imgs[1], imgs[2])[1]))
    informar(float(imgs[1].std()) > 15, "the live deck has content (std. dev. %.1f)" % float(imgs[1].std()))
    # coincides with the scaled video (the video is 16:9, same as the output: cover == contain)
    ref = referencia_video(next(iter(__import__("catalog").listar_assets()["videos"].values())), 256, 144)
    cand = np.asarray(Image.fromarray(np.asarray(imgs[2], np.uint8)).resize((256, 144), Image.BILINEAR)).astype(np.float64)
    mejor = min(np.abs(cand - f[..., :3]).mean() for f in ref)
    informar(mejor < 12.0, "the live deck resembles some video frame (min. avg. diff. %.2f)" % mejor)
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
                 "without decoder: the deck does not fall (decks.A.error None) and fuentes.live carries a warning and error: %s"
                 % str(fuente.get("aviso"))[:80])
        informar(float(img.std()) > 0, "y shows the marker instead of leaving the screen empty (dev. %.1f)" % float(img.std()))
        b.liberar()
        sin_errores(gl, "with the live deck without decoder")
    finally:
        if previo is None:
            os.environ.pop("SHADERDESK_VIDEO", None)
        else:
            os.environ["SHADERDESK_VIDEO"] = previo


# ---------------------------------------------------------------------------------------
# Complete renderer (for e, f)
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
    """A renderer (new or old) over the real GL with a sequence of frames."""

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
# e) without channels == before
# ---------------------------------------------------------------------------------------
class Traza:
    """Proxy of a Shim that logs the name of each gl* function called."""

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
    """renderer.py and decks.py from the previous copy, the renderer tied to THEIR decks.py."""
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
    # the copy does not carry shaders/: the old decks.py reads the GLSL from the real folder
    viejo.SHADERS_DIR = os.path.join(RAIZ, "shaders")
    viejo.RAIZ_DIR = RAIZ
    return renderer, viejo


def prueba_e(gl, antes):
    import catalog
    print("\n[e] no channels: same as before (%s)" % antes)
    limpiar_errores(gl)
    renderer_antes, decks_antes = cargar_antiguo(antes)
    informar(decks_antes is not sys.modules["decks"] and not hasattr(decks_antes, "FABRICA_CANALES"),
             "the previous copy is indeed another version of decks.py (without channel hook)")
    ids = ["neon"]
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "shaders", "*.glsl"))):
        ident = os.path.splitext(os.path.basename(ruta))[0]
        with open(ruta) as f:
            decl = catalog.analizar_fuente(f.read())
        if decl["dirigido"] or decl["usa_canales"]:
            continue
        ids.append(ident)
    print("  %d shaders without channels: %s" % (len(ids), ", ".join(ids)))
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
                 "%-22s identical pixels (max diff %d), same %d gl* calls, same draw passes"
                 % (ident, maxs, len(tn.registro)))
        if ident == "neon":
            guardar("canal_e_neon_antes_despues.png", ia, ib, np.abs(ia - ib) * 8)
        viejo.liberar()
        nuevo.liberar()
    sin_errores(gl, "in comparison with the previous copy")


# ---------------------------------------------------------------------------------------
# f) demos and texture source
# ---------------------------------------------------------------------------------------
def prueba_f(gl):
    import catalog
    import decks_texture as dt
    print("\n[f] demo shaders, texture source and ch0/ch1 parameters")
    limpiar_errores(gl)

    # --- refraccion_circuitos: textures in iChannel0/1 ---
    st = nuevo_store(shader="refraccion_circuitos", deckA="neon", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    fotos = [b.pintar(t, k) for k, t in enumerate((1.0, 3.0, 5.5), start=1)]
    informar(all(float(f.std()) > 20 for f in fotos), "refraccion_circuitos has content (dev. %s)"
             % [round(float(f.std()), 1) for f in fotos])
    informar(estadisticas(fotos[0], fotos[1])[1] > 3, "y animates: avg. diff %.1f between frames"
             % estadisticas(fotos[0], fotos[1])[1])
    informar(not any((f >= 255).all(axis=2).mean() > 0.2 for f in fotos), "no saturation (white px <= 20%)")
    rs = st.state()["render"]["fuentes"]["neon"]
    informar(rs["error"] is None and rs["canales"]["canales"]["imagen"]["0"].startswith("textura:circuitos"),
             "decks.estado: no error, channels %s" % rs["canales"]["canales"])
    base = b.pintar(3.0, 10)
    st.update({"ch0": "textura:voronoi_neon", "ch1": "textura:plasma"})
    cambiada = b.pintar(3.0, 11)
    informar(estadisticas(base, cambiada)[1] > 8, "ch0/ch1 change the image (average diff. %.1f) without recompiling"
             % estadisticas(base, cambiada)[1])
    informar(rs is not None and b.r._decks._ent["neon"].inst._id == "refraccion_circuitos", "the shader remains the same")
    st.update({"ch0": "auto", "ch1": "auto"})
    vuelta = b.pintar(3.0, 12)
    informar(estadisticas(base, vuelta)[0] <= 1, "ch0/ch1=auto returns the original image (max diff %d)"
             % estadisticas(base, vuelta)[0])
    st.update({"ch1": "ninguno"})
    sin_ruido = b.pintar(3.0, 13)
    informar(estadisticas(base, sin_ruido)[1] > 0.3, "ch1=ninguno removes the ripple (avg diff %.2f)"
             % estadisticas(base, sin_ruido)[1])
    guardar("canal_f_refraccion_circuitos.png", fotos[0], fotos[1], fotos[2])
    guardar("canal_f_refraccion_ch.png", base, cambiada, sin_ruido)
    b.liberar()
    sin_errores(gl, "with refraccion_circuitos")

    # --- chromatic echo: feedback buffer ---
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
             "stable after 150 frames, no burning or blackout (mean %.1f, dev. %.1f)"
             % (medias[149], float(capt[150].std())))
    informar(estadisticas(capt[40], capt[150])[1] > 3, "sigue evolucionando (dif. media f40 vs f150: %.1f)"
             % estadisticas(capt[40], capt[150])[1])
    rs = st.state()["render"]["fuentes"]["neon"]
    informar(rs["error"] is None and rs["canales"]["formato_buffers"] == "RGBA16F" and rs["canales"]["pasadas"] == ["A", "imagen"],
             "decks.estado: passes %s, buffers %s" % (rs["canales"]["pasadas"], rs["canales"]["formato_buffers"]))
    print("        (informative: %.1f ms per frame on the PC (Mesa); Pi 4 is not measured)" % (seg * 1000))
    # the tone responds to the hue parameter
    st.update({"hue": 0.7})
    for k in range(151, 201):
        img = b.pintar(k / 25.0, k)
    st.update({"hue": 0.3})
    guardar("canal_f_eco_cromatico.png", capt[10], capt[40], capt[150], img)
    # and a frame 0 from scratch always starts black (buffers to zero)
    b.liberar()
    sin_errores(gl, "with eco_cromatico")

    # --- source texture: cover and contain ---
    st = nuevo_store(shader="neon", deckA="texture", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    nombres = catalog.nombres_imagen()
    st.update({"image": "marmol", "fit": "cover"})
    cover = b.pintar(1.0, 1)
    st.update({"fit": "contain"})
    contain = b.pintar(1.0, 2)
    ref = imagen_ref("marmol")
    informar(float(cover[:, :4].max()) > 0 and float(cover[:3, :].max()) > 0,
             "cover fills the screen: edges with image")
    mitad = (W - H) // 2
    informar(int(contain[:, :mitad - 2].max()) == 0 and int(contain[:, W - mitad + 2:].max()) == 0
             and int(contain[:, mitad + 4:W - mitad - 4].min()) >= 0 and float(contain[:, mitad + 8:W - mitad - 8].mean()) > 5,
             "contain leaves the square image whole with black side bars (%d px)" % mitad)
    # center: cover and contain coincide with the center of the scaled image
    c = ref[128, 128, :3]
    informar(np.abs(cover[180, 320, :3] - c).max() <= 40 and np.abs(contain[180, 320, :3] - c).max() <= 40,
             "the center of the output is the center of the image (%s ~ %s)" % (cover[180, 320, :3].tolist(), c.tolist()))
    # the image 256x256 scaled to 360x360 with contain == numpy bilinear (same dimensions)
    esc = np.asarray(Image.fromarray(ref[..., :3].astype(np.uint8)).resize((H, H), Image.BILINEAR)).astype(np.float64)
    zona = contain[:, mitad:mitad + H, :3].astype(np.float64)
    informar(np.abs(zona - esc).mean() < 6.0, "contain == rescaled image to %dx%d (avg. diff %.2f; mipmap on reduction/amplification)"
             % (H, H, np.abs(zona - esc).mean()))
    try:
        st.update({"image": "no_existe_ni_en_sueno"})
        rechazado = False
    except ValueError:
        rechazado = True
    informar(rechazado, "the model rejects an image not in assets/ (validated against real files)")
    # an image that disappears AFTER validation: the source falls first, without breaking the render
    primera = nombres[0]
    st.update({"image": primera, "fit": "cover"})
    esperada = b.pintar(1.0, 3)
    otra = nombres[1]
    st.update({"image": otra, "fit": "cover"})
    original = catalog.nombres_imagen
    catalog.nombres_imagen = lambda: [primera]        # `otra` is no longer in assets/
    try:
        try:
            img = b.pintar(1.0, 4)
            sin_caida = True
        except Exception as e:
            sin_caida, img = False, esperada
            print("  exception: %r" % e)
    finally:
        catalog.nombres_imagen = original
    informar(sin_caida and np.abs(img - esperada).max() <= 1,
             "an image that disappears after validation does not break the render: the first one is shown (%s)" % primera)
    caps = []
    for nombre in nombres[:4]:
        st.update({"image": nombre, "fit": "cover"})
        caps.append(b.pintar(1.0, 5))
    guardar("canal_f_texture.png", cover, contain, *caps[:2])
    b.liberar()
    dt.liberar_imagenes()
    sin_errores(gl, "with the texture source")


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
        informar(catalog.validar(catalog.analizar_fuente(FS["tira"])) == [], "the cube:<n> declaration validates against assets")

        d = Directo(gl, 6, 2, FS)
        img = d.pintar("tira")
        mx = max(int(np.abs(img[0, i, :3] - np.array(c)).max()) for i, c in enumerate(colores))
        informar(mx <= 1, "strip 6:1: each direction +-X, +-Y, +-Z gives its face (max diff %d): %s"
                 % (mx, [img[0, i, :3].tolist() for i in range(6)]))
        informar(d.estado()["error"] is None and not d.estado()["canales"].get("aviso"), "no error or warning")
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
        informar(not malos, "equirectangular 2:1: %d directions == longitude/latitude formula (failures: %s)"
                 % (len(diagonales), malos[:2]))
        cubo = dt._cache.obtener(gl, "cielo_equirect", "lineal", "sujeto", False, cubo=True)
        informar(cubo.ancho == cubo.alto == 64, "faces of %dx%d (side = height of the image)" % (cubo.ancho, cubo.alto))
        d.liberar()
        sin_errores(gl, "with cubemaps")
    finally:
        catalog.ASSETS_DIR = asset_viejo
        dt.liberar_imagenes()
        dt.reiniciar_cache()
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------------------
def main():
    global SALIDA
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--antes", default=None, help="folder with previous copy of decks.py and renderer.py")
    ap.add_argument("--salida", default=SALIDA, help="where to save PNG captures")
    ap.add_argument("--solo", default="a,b,c,e,f,g")
    args = ap.parse_args()
    SALIDA = args.salida
    os.makedirs(SALIDA, exist_ok=True)
    solo = set(args.solo.split(","))

    gl = glshim.abrir(W, H)
    glshim.instalar_shaderbang()
    print("GL: %s" % gl.descripcion)
    import decks
    import decks_texture                                   # noqa: F401  (registers texture, live, and the hook)
    informar("texture" in decks.SOURCES and "live" in decks.SOURCES and decks.FABRICA_CANALES is not None,
             "decks_texture loaded: sources %s, channel hook installed" % sorted(decks.SOURCES))
    if "a" in solo:
        prueba_a(gl)
    if "b" in solo:
        prueba_b(gl)
    if "c" in solo:
        prueba_c(gl)
        prueba_c_live(gl, args.antes)
    if "e" in solo:
        if not args.antes:
            print("\n[e] skipped: missing --antes")
        else:
            prueba_e(gl, args.antes)
    if "f" in solo:
        prueba_f(gl)
    if "g" in solo:
        prueba_g(gl)
    sin_errores(gl, "when finished")
    print()
    if fallos:
        print("FAILED %d checks:" % len(fallos))
        for f in fallos:
            print("  - " + f)
        return 1
    print("everything correct; captures in %s" % SALIDA)
    return 0


if __name__ == "__main__":
    sys.exit(main())
