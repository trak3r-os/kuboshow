"""Textures, multipass buffers and video as iChannel of the Shader Desk (task 2.2).

This module (loaded by decks.cargar_opcionales via FUENTES_OPCIONALES) provides three things:

  1. The deck sources "texture" (an image from assets/ to full screen, cover or
     contain fit) and "live" (a video from assets/, or capture, to full screen).
  2. The CHANNELS machinery of Shadertoy shaders: iChannel0..3 with 2D textures, cubemaps,
     video and multipass buffers with feedback (Buffer A..D, ping-pong), plus
     iChannelResolution[4], iChannelTime[4], iTimeDelta and iDate. It hooks to decks.Neon by
     `decks.FABRICA_CANALES` (see `fabrica`): a shader without channels does NOT go through here and is drawn
     with exactly the same GL calls as before. The syntax with which a shader declares
     its channels and passes is in catalog.py (headers `//!`).
  3. `cargar_imagen(nombre)`: GL texture of an asset with LRU cache and memory budget,
     reusable by other modules (event layer, etc.).

IMAGES. assets/<nombre>.png|.ppm|.jpg are decoded with Pillow, reduced to 1024 px on the side
as a maximum and uploaded as RGBA8. Global LRU cache with 64 MB budget (Raspberry Pi 4 with
1 GB): when exceeded, the least used ones are discarded; those requested in the last half second are
never discarded (the budget is soft). Consumers must request the texture in each
frame (it is a dictionary access) instead of saving its id. Without vflip, row 0 of the
texture is the first row of the image; with vflip=True (default, like Shadertoy) the image
appears right with v=1 at the top.

VIDEO. assets/<nombre>.mp4 is decoded to 160-320 px on the side (256 by default) in a thread with
2-frame queue: the render never waits. PyAV is used if available (python3-av) and, if not, a
subprocess `ffmpeg -f rawvideo` (with ffprobe for the dimensions). The video clock is the real clock
(ctx.ahora): if the decoder falls behind, the video clock stops instead of jumping (slow motion,
never accumulated offset). Without PyAV or ffmpeg, the channel stays black and the warning goes to
decks.estado()["sources"][...]; the show does not crash. The video restarts automatically when
reaching the end.

HDMI/V4L2 CAPTURE (implemented and tested with an MS2109 on the Pi 4). A UVC capture device
appears as /dev/videoN and is used as another video, with the name `captura<N>`: live deck
`video=captura0`, shader channel `ch0=video:captura0`. The decoder launches ffmpeg with
`-f v4l2 -input_format mjpeg -video_size 640x480 -framerate 25` and does not repeat when reaching EOF:
if the device fails or is disconnected, ffmpeg is relaunched every ESPERA_REINTENTO_CAPTURA seconds
and the texture stays on the last frame. Devices are detected by sysfs at startup (catalog.listar_capturas);
only ffmpeg is needed (without PyAV).

SHADER CHANNELS. Each pass declares `//! iChannelN = ...` (catalog.py). In the final pass
the desk parameters ch0..ch3 (auto | none | buffer:A..D | texture:<n> | video:<n>)
override what is declared; "auto" leaves what is declared. A pass that does not declare a channel
leaves it black. Textures are sampled without color conversion (sRGB values as is, like
Shadertoy). Buffers are RGBA16F (if the context cannot render in half float,
RGBA8; it is noted in status) at the output resolution, with linear filter and clamp border unless
otherwise declared (mipmap in buffer/video is treated as linear). iFrame of a shader with
channels counts from 0 when it is started. While no other shader is requested, a change in ch0..ch3
does not recompile anything.
"""
import collections
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import importlib.util

import catalog
import contour_field
import decks
import video_loop

# ---------------------------------------------------------------------------
# GL constants (with numeric values in case the gl module does not expose them)
# ---------------------------------------------------------------------------

_VALORES = {
    "GL_TEXTURE_2D": 0x0DE1, "GL_TEXTURE_CUBE_MAP": 0x8513,
    "GL_TEXTURE_CUBE_MAP_POSITIVE_X": 0x8515,
    "GL_TEXTURE_MIN_FILTER": 0x2801, "GL_TEXTURE_MAG_FILTER": 0x2800,
    "GL_TEXTURE_WRAP_S": 0x2802, "GL_TEXTURE_WRAP_T": 0x2803, "GL_TEXTURE_WRAP_R": 0x8072,
    "GL_RGBA": 0x1908, "GL_RGBA8": 0x8058, "GL_RGBA16F": 0x881A, "GL_HALF_FLOAT": 0x140B,
    "GL_UNSIGNED_BYTE": 0x1401, "GL_LINEAR": 0x2601, "GL_NEAREST": 0x2600,
    "GL_LINEAR_MIPMAP_LINEAR": 0x2703, "GL_REPEAT": 0x2901, "GL_CLAMP_TO_EDGE": 0x812F,
    "GL_TEXTURE0": 0x84C0, "GL_FRAMEBUFFER": 0x8D40, "GL_COLOR_ATTACHMENT0": 0x8CE0,
    "GL_FRAMEBUFFER_COMPLETE": 0x8CD5, "GL_COLOR_BUFFER_BIT": 0x4000,
}


def _k(gl, nombre):
    return getattr(gl, nombre, _VALORES[nombre])


def _ent(valor):
    """Id de objeto GL como int normal (PyOpenGL devuelve a veces numpy.uint32)."""
    return int(valor)


# ---------------------------------------------------------------------------
# Texture sampling and upload parameters
# ---------------------------------------------------------------------------

def aplicar_muestreo(gl, objetivo, filtro, borde, mipmaps=True):
    """Filter and border of the linked texture. filter: linear|near|mipmap (mipmap only if the
    texture has mipmaps; if not, it is linear). border: clamp|repeat."""
    if filtro == "cercano":
        mag = mn = _k(gl, "GL_NEAREST")
    else:
        mag = _k(gl, "GL_LINEAR")
        mn = _k(gl, "GL_LINEAR_MIPMAP_LINEAR") if (filtro == "mipmap" and mipmaps) else mag
    envolver = _k(gl, "GL_REPEAT") if borde == "repetir" else _k(gl, "GL_CLAMP_TO_EDGE")
    gl.glTexParameteri(objetivo, _k(gl, "GL_TEXTURE_MIN_FILTER"), mn)
    gl.glTexParameteri(objetivo, _k(gl, "GL_TEXTURE_MAG_FILTER"), mag)
    gl.glTexParameteri(objetivo, _k(gl, "GL_TEXTURE_WRAP_S"), envolver)
    gl.glTexParameteri(objetivo, _k(gl, "GL_TEXTURE_WRAP_T"), envolver)
    if objetivo == _k(gl, "GL_TEXTURE_CUBE_MAP"):
        gl.glTexParameteri(objetivo, _k(gl, "GL_TEXTURE_WRAP_R"), envolver)


def subir_rgba(gl, datos, ancho, alto, filtro="lineal", borde="sujeto"):
    """2D RGBA8 texture with `datos` (RGBA bytes, row 0 first). Returns the id."""
    t2d = _k(gl, "GL_TEXTURE_2D")
    tex = _ent(gl.glGenTextures(1))
    gl.glBindTexture(t2d, tex)
    gl.glTexImage2D(t2d, 0, _k(gl, "GL_RGBA8"), ancho, alto, 0, _k(gl, "GL_RGBA"),
                    _k(gl, "GL_UNSIGNED_BYTE"), datos)
    mip = filtro == "mipmap"
    if mip:
        gl.glGenerateMipmap(t2d)
    aplicar_muestreo(gl, t2d, filtro, borde, mip)
    gl.glBindTexture(t2d, 0)
    return tex


# ---------------------------------------------------------------------------
# Images: decoding, cache and cargar_imagen()
# ---------------------------------------------------------------------------

MAX_LADO_IMAGEN = 1024
MAX_PIXELES_FICHERO = 40_000_000
PRESUPUESTO_BYTES = 64 * 1024 * 1024
PROTEGIDA_S = 0.5            # a texture requested less than this is not discarded
REINTENTO_FALLO_S = 3.0

Imagen = collections.namedtuple("Image", "tex ancho alto")
Imagen.__doc__ = ("GL texture of an asset: id (cache property: do not delete it), width and height "
                  "in texture pixels (already reduced if the file was larger than 1024 px).")


def _pillow():
    try:
        from PIL import Image
    except ImportError:
        raise RuntimeError("missing Pillow (pip install pillow) to load images")
    return Image


def decodificar_imagen(ruta, maxlado=MAX_LADO_IMAGEN, vflip=True):
    """(RGBA bytes, width, height) of the image, reduced to `maxlado` as maximum.
    With vflip, row 0 of the data is the LAST row of the image (GL texture convention
    with v=1 at the top)."""
    Image = _pillow()
    with Image.open(ruta) as im:
        w, h = im.size
        if w * h > MAX_PIXELES_FICHERO:
            raise ValueError("image too large (%dx%d)" % (w, h))
        im = im.convert("RGBA")
        if max(w, h) > maxlado:
            f = maxlado / float(max(w, h))
            remuestreo = getattr(Image, "Resampling", Image).LANCZOS
            im = im.resize((max(1, int(round(w * f))), max(1, int(round(h * f)))), remuestreo)
        datos = im.tobytes("raw", "RGBA", 0, -1 if vflip else 1)
        return datos, im.size[0], im.size[1]


# --- cubemaps from an image (equirectangular 2:1, strip 6:1 or a repeated face) ---

def _equirect_a_caras(arr, lado):
    """6 arrays (side, side, 4) uint8 (order +X -X +Y -Y +Z -Z) from an equirectangular image
    (center = direction -Z, up = +Y)."""
    import numpy as np
    h, w = arr.shape[:2]
    k = (np.arange(lado) + 0.5) / lado * 2.0 - 1.0
    s, t = np.meshgrid(k, k)                    # s: columna (0..1 -> -1..1), t: fila hacia abajo
    uno = np.ones_like(s)
    # face selection table of the GL specification (sc, tc, ma)
    direcciones = [(uno, -t, -s), (-uno, -t, s), (s, uno, t), (s, -uno, -t),
                   (s, -t, uno), (-s, -t, -uno)]
    fuente = arr.astype(np.float32)
    caras = []
    for rx, ry, rz in direcciones:
        lon = np.arctan2(rx, -rz)
        lat = np.arctan2(ry, np.hypot(rx, rz))
        x = (0.5 + lon / (2.0 * math.pi)) * w - 0.5
        y = np.clip((0.5 - lat / math.pi) * h - 0.5, 0.0, h - 1.0)
        x0 = np.floor(x).astype(int)
        y0 = np.minimum(np.floor(y).astype(int), h - 1)
        fx, fy = (x - x0)[..., None], (y - y0)[..., None]
        xa, xb = x0 % w, (x0 + 1) % w
        yb = np.minimum(y0 + 1, h - 1)
        v = (fuente[y0, xa] * (1 - fx) + fuente[y0, xb] * fx) * (1 - fy) \
            + (fuente[yb, xa] * (1 - fx) + fuente[yb, xb] * fx) * fy
        caras.append(np.clip(v + 0.5, 0, 255).astype(np.uint8))
    return caras


def decodificar_cubo(ruta):
    """(list of 6 RGBA bytes, side). By proportion: 2:1 -> equirectangular; 6:1 -> strip of
    faces +X -X +Y -Y +Z -Z; other -> the central square repeated on the 6 faces."""
    import numpy as np
    datos, w, h = decodificar_imagen(ruta, MAX_LADO_IMAGEN, vflip=False)
    arr = np.frombuffer(datos, np.uint8).reshape(h, w, 4)
    if abs(w / float(h) - 2.0) < 0.02:
        lado = int(min(512, h))
        caras = _equirect_a_caras(arr, lado)
    elif abs(w / float(h) - 6.0) < 0.05:
        lado = h
        caras = [arr[:, i * lado:(i + 1) * lado] for i in range(6)]
    else:
        lado = min(w, h)
        x0, y0 = (w - lado) // 2, (h - lado) // 2
        caras = [arr[y0:y0 + lado, x0:x0 + lado]] * 6
    return [np.ascontiguousarray(c).tobytes() for c in caras], lado


class _EntradaCache:
    __slots__ = ("imagen", "bytes", "tocada", "objetivo")

    def __init__(self, imagen, nbytes, objetivo):
        self.imagen = imagen
        self.bytes = nbytes
        self.objetivo = objetivo
        self.tocada = time.monotonic()


class CacheImagenes:
    """LRU cache of image textures with byte budget. Linked to ONE GL context (the
    `gl` object it was last used with: if it changes, the entries are forgotten)."""

    def __init__(self, presupuesto=PRESUPUESTO_BYTES, maxlado=MAX_LADO_IMAGEN):
        self.presupuesto = presupuesto
        self.maxlado = maxlado
        self._gl = None
        self._ent = collections.OrderedDict()
        self._fallos = {}
        self.decodificadas = 0            # how many images have been uploaded (for testing)

    # --- consulta ---
    @property
    def bytes_usados(self):
        return sum(e.bytes for e in self._ent.values())

    def nombres(self):
        return [k[1] for k in self._ent]

    def _atar(self, gl):
        if self._gl is not gl:
            self._ent.clear()
            self._fallos.clear()
            self._gl = gl

    # --- carga ---
    def obtener(self, gl, nombre, filtro="lineal", borde="sujeto", vflip=True, cubo=False):
        self._atar(gl)
        clave = ("cubo" if cubo else "imagen", nombre, filtro, borde, bool(vflip))
        e = self._ent.get(clave)
        if e is not None:
            e.tocada = time.monotonic()
            self._ent.move_to_end(clave)
            return e.imagen
        previo = self._fallos.get(clave)
        if previo is not None and time.monotonic() - previo[0] < REINTENTO_FALLO_S:
            raise RuntimeError(previo[1])
        try:
            e = self._cargar(gl, clave, nombre, filtro, borde, vflip, cubo)
        except Exception as ex:
            self._fallos[clave] = (time.monotonic(), "%s: %s" % (nombre, ex))
            raise RuntimeError(self._fallos[clave][1])
        self._fallos.pop(clave, None)
        self._ent[clave] = e
        self._evictar(gl, clave)
        return e.imagen

    def _cargar(self, gl, clave, nombre, filtro, borde, vflip, cubo):
        base, ext = os.path.splitext(nombre)
        if ext.lower() in catalog.EXT_IMAGEN:
            nombre = base
        ruta = catalog.ruta_asset("imagenes", nombre)
        if ruta is None:
            raise FileNotFoundError("the image %r does not exist in assets/" % nombre)
        if cubo:
            caras, lado = decodificar_cubo(ruta)
            tex = self._subir_cubo(gl, caras, lado, filtro, borde)
            ancho = alto = lado
            nbytes = int(6 * lado * lado * 4 * (4.0 / 3.0 if filtro == "mipmap" else 1.0))
            objetivo = _k(gl, "GL_TEXTURE_CUBE_MAP")
        else:
            datos, ancho, alto = decodificar_imagen(ruta, self.maxlado, vflip)
            tex = subir_rgba(gl, datos, ancho, alto, filtro, borde)
            nbytes = int(ancho * alto * 4 * (4.0 / 3.0 if filtro == "mipmap" else 1.0))
            objetivo = _k(gl, "GL_TEXTURE_2D")
        self.decodificadas += 1
        return _EntradaCache(Imagen(tex, ancho, alto), nbytes, objetivo)

    @staticmethod
    def _subir_cubo(gl, caras, lado, filtro, borde):
        objetivo = _k(gl, "GL_TEXTURE_CUBE_MAP")
        tex = _ent(gl.glGenTextures(1))
        gl.glBindTexture(objetivo, tex)
        for i, datos in enumerate(caras):
            gl.glTexImage2D(_k(gl, "GL_TEXTURE_CUBE_MAP_POSITIVE_X") + i, 0, _k(gl, "GL_RGBA8"),
                            lado, lado, 0, _k(gl, "GL_RGBA"), _k(gl, "GL_UNSIGNED_BYTE"), datos)
        mip = filtro == "mipmap"
        if mip:
            gl.glGenerateMipmap(objetivo)
        aplicar_muestreo(gl, objetivo, filtro, borde, mip)
        gl.glBindTexture(objetivo, 0)
        return tex

    # --- presupuesto ---
    def _evictar(self, gl, protegida):
        ahora = time.monotonic()
        usados = self.bytes_usados
        for clave in list(self._ent):
            if usados <= self.presupuesto:
                break
            e = self._ent[clave]
            if clave == protegida or ahora - e.tocada < PROTEGIDA_S:
                continue
            usados -= e.bytes
            self._borrar(gl, clave)

    def _borrar(self, gl, clave):
        e = self._ent.pop(clave)
        decks._borrar(gl, "Textures", e.imagen.tex)

    def liberar(self, nombre=None):
        """Clears the textures from the cache (all or those of an asset)."""
        gl = self._gl
        for clave in list(self._ent):
            if nombre is None or clave[1] == nombre:
                self._borrar(gl, clave)
        if nombre is None:
            self._fallos.clear()


_cache = CacheImagenes()
_GL_ACTUAL = None


def usar_gl(gl):
    """Sets the default GL context of cargar_imagen() (the sources of this module do it
    themselves on startup)."""
    global _GL_ACTUAL
    _GL_ACTUAL = gl


def cargar_imagen(nombre, gl=None, filtro="lineal", borde="sujeto", vflip=True):
    """GL texture from assets/<nombre>.png|.ppm|.jpg -> Image(tex, width, height).

    `nombre` is the file name without extension (catalog.nombres_imagen() lists them). It must be
    called with the active GL context (render thread). The texture belongs to the cache: do not
    delete it; request it again in each frame (cheap) instead of saving the id. filter:
    linear|nearest|mipmap; border: clamp|repeat; with vflip (default) the image appears right
    with v=1 at the top. Raises FileNotFoundError/RuntimeError if it does not exist or cannot be decoded
    (failures are remembered for 3 s to avoid retrying in each frame). An image is reduced to
    1024 px on the side; the cache discards the least used ones above 64 MB."""
    gl = gl if gl is not None else _GL_ACTUAL
    if gl is None:
        raise RuntimeError("cargar_imagen needs a GL context: pass gl=... or call usar_gl(gl)")
    return _cache.obtener(gl, nombre, filtro, borde, vflip)


def cargar_cubo(nombre, gl=None, filtro="mipmap"):
    """GL Cubemap from assets/<nombre> (2:1 equirectangular, 6:1 strip or single face)."""
    gl = gl if gl is not None else _GL_ACTUAL
    if gl is None:
        raise RuntimeError("cargar_cubo needs a GL context")
    return _cache.obtener(gl, nombre, filtro, "sujeto", False, cubo=True)


def liberar_imagenes(nombre=None):
    """Releases textures from the image cache (all, or those of an asset)."""
    _cache.liberar(nombre)


def reiniciar_cache(presupuesto=PRESUPUESTO_BYTES):
    """New and empty cache (tests). Does not delete textures: release them first with liberar_imagenes()."""
    global _cache
    _cache = CacheImagenes(presupuesto)
    return _cache


# ---------------------------------------------------------------------------
# Fitting an image to the screen (cover / contain)
# ---------------------------------------------------------------------------

def encajar(iw, ih, w, h, modo="cover"):
    """Size (output px) with which an image iw x ih is drawn on a screen w x h:
    cover fills the screen by cropping; contain leaves it whole with black bars."""
    if iw <= 0 or ih <= 0:
        return float(w), float(h)
    escala = max(w / float(iw), h / float(ih)) if modo != "contain" else min(w / float(iw), h / float(ih))
    return iw * escala, ih * escala


# ---------------------------------------------------------------------------
# Video: decoder in thread (PyAV or ffmpeg by subprocess)
# ---------------------------------------------------------------------------

LADO_VIDEO = 256
LADO_VIDEO_MIN, LADO_VIDEO_MAX = 160, 320
COLA_VIDEO = 2
COLA_VIDEO_FICHERO = 8           # files: enough queued frames to cover reopening at the loop point
ANTICIPO_S = 1.0                 # ffmpeg backend: start the next pass this long before the current one ends
PREFIJO_V4L2 = "v4l2:"
CAPTURA_W, CAPTURA_H, CAPTURA_FPS = 640, 480, 25.0    # MJPEG mode announced by UVC capture devices
ESPERA_REINTENTO_CAPTURA = 2.0


class SinDecodificador(RuntimeError):
    """No PyAV nor ffmpeg: the video degrades to a black channel."""


def _hay_modulo(nombre):
    try:
        return importlib.util.find_spec(nombre) is not None
    except (ImportError, ValueError):
        return False


def elegir_backend(forzado=None):
    """"av" | "ffmpeg" | None. The variable SHADERDESK_VIDEO=av|ffmpeg|ninguno forces it."""
    forzado = (forzado or os.environ.get("SHADERDESK_VIDEO", "")).strip().lower()
    if forzado == "ninguno":
        return None
    candidatos = [forzado] if forzado in ("av", "ffmpeg") else ["av", "ffmpeg"]
    for c in candidatos:
        if c == "av" and _hay_modulo("av") and _hay_modulo("numpy"):
            return "av"
        if c == "ffmpeg" and shutil.which("ffmpeg") and shutil.which("ffprobe"):
            return "ffmpeg"
    return None


def _ajustar_lado(w, h, lado):
    """Output dimensions: larger side <= side (clamped to 160..320), no upscaling."""
    lado = max(LADO_VIDEO_MIN, min(LADO_VIDEO_MAX, int(lado)))
    f = min(1.0, lado / float(max(w, h)))
    return max(2, int(round(w * f / 2.0)) * 2), max(2, int(round(h * f / 2.0)) * 2)


def _fps(texto, defecto=25.0):
    try:
        if "/" in str(texto):
            a, b = str(texto).split("/")
            v = float(a) / float(b)
        else:
            v = float(texto)
        return v if 1.0 <= v <= 240.0 else defecto
    except (TypeError, ValueError, ZeroDivisionError):
        return defecto


def sondear_video(ruta, backend):
    """(width, height, fps, duration_s or None) of the video."""
    if backend == "av":
        import av
        with av.open(ruta) as c:
            s = c.streams.video[0]
            fps = _fps(s.average_rate or s.guessed_rate)
            dur = None
            if s.duration is not None and s.time_base is not None:
                dur = float(s.duration * s.time_base)
            elif c.duration:
                dur = c.duration / 1e6
            return int(s.codec_context.width), int(s.codec_context.height), fps, dur
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate,duration", "-of", "json", ruta],
        capture_output=True, timeout=15, check=True).stdout
    s = json.loads(salida)["streams"][0]
    try:
        dur = float(s.get("duration"))
    except (TypeError, ValueError):
        dur = None
    return int(s["width"]), int(s["height"]), _fps(s.get("r_frame_rate")), dur


class DecodificadorVideo:
    """Decodes a video in a loop in a thread and leaves RGBA frames (rights, row 0 down =
    GL texture convention with v=1 up) in a COLA_VIDEO queue as maximum; the thread
    waits when it is full and the consumer (`tomar`) never waits.

    Times (pts) are accumulated throughout the rounds: the playback is not
    "restarted" to the consumer's eyes, only the position (pts % duration)."""

    def __init__(self, ruta, lado=LADO_VIDEO, backend=None, cola=COLA_VIDEO, bucle=True):
        self.ruta = ruta
        self.vivo = str(ruta).startswith(PREFIJO_V4L2)
        if self.vivo:
            # Capturer: only via ffmpeg (-f v4l2), no probing; the always MJPEG mode is requested.
            if not shutil.which("ffmpeg"):
                raise SinDecodificador("the capturer needs ffmpeg")
            self.backend = "ffmpeg"
            w, h, self.fps, dur = CAPTURA_W, CAPTURA_H, CAPTURA_FPS, None
            bucle = True
        else:
            self.backend = backend or elegir_backend()
            if self.backend is None:
                raise SinDecodificador("no PyAV or ffmpeg: install python3-av or ffmpeg")
            w, h, self.fps, dur = sondear_video(ruta, self.backend)
        self.ancho, self.alto = _ajustar_lado(w, h, lado)
        self.duracion = dur if dur and dur > 0 else None
        self._medida = False                  # exact duration measured at the end of the first lap
        self.cola_max = max(1, int(cola))
        self.bucle = bucle
        self.repeat = True
        self.error = None
        self.vueltas = 0
        self.decodificados = 0
        self.terminado = False
        self._base = 0.0
        self.region = None                    # (a, b) in seconds of the file; None = entire file
        self.origen = 0.0                     # where the first pass of this epoch starts
        self.modo, self.fundido = "loop", video_loop.FADE_DEFAULT     # loop mode of the next epoch
        self.aviso_modo = None                # why the current epoch plays as a plain loop
        self._forma = None                    # ("pingpong", lo, frames) | ("crossfade", lo, hi, fade)
        self._vaiven = None                   # ((lo, hi), frames, reserved bytes) of the ping-pong
        self._cabecera = None                 # ((lo, hi, n), frames) dissolved into the end
        self._previsto = None                 # ((start, end), ffmpeg process) of the next pass
        self.epoca = 0                        # rises with each reposition(): the queues are not mixed
        self._epoca_prod = 0
        self._cv = threading.Condition()
        self._cola = collections.deque()
        self._parar = False
        self._hilo = None
        self._proc = None

    # --- lifecycle ---
    def iniciar(self):
        if self._hilo is None:
            self._hilo = threading.Thread(target=self._bucle, name="video-" + os.path.basename(self.ruta),
                                          daemon=True)
            self._hilo.start()
        return self

    def cerrar(self):
        with self._cv:
            self._parar = True
            self._cv.notify_all()
        proc = self._proc
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        if self._hilo is not None and self._hilo is not threading.current_thread():
            self._hilo.join(timeout=2.0)
        self._hilo = None
        self._descartar()

    # --- consumer (render thread) ---
    def tomar(self, posicion):
        """The last frame whose pts <= position (discards the previous ones), as
        (pts, bytes), or None if there is no new one. Does not wait."""
        with self._cv:
            ultimo = None
            while self._cola and self._cola[0][0] <= posicion:
                ultimo = self._cola.popleft()
            if ultimo is not None:
                self._cv.notify_all()
            return ultimo

    def tomar_primero(self, epoca):
        """The oldest frame in the `epoca` queue (to synchronize the clock after a jump)."""
        with self._cv:
            if epoca != self.epoca or not self._cola:
                return None
            fr = self._cola.popleft()
            self._cv.notify_all()
            return fr

    def set_repeat(self, repeat):
        if self.repeat != repeat:
            with self._cv:
                self.repeat = repeat
                self._cv.notify_all()

    def set_modo(self, modo, fundido=video_loop.FADE_DEFAULT):
        """Loop mode (video_loop.MODES) and dissolve seconds. Applies from the next reposicionar()."""
        self.modo, self.fundido = modo, fundido

    def reposicionar(self, origen=0.0, region=None):
        """Jumps to `origen` (seconds of the file) and loops over `region` = (a, b) or over
        the entire file if it is None. The pts start again at 0 in the new epoch. Does
        nothing with a capturer."""
        if self.vivo:
            return
        with self._cv:
            self.region = tuple(region) if region else None
            lo, hi = self.region if self.region else (0.0, self.duracion)
            origen = max(0.0, float(origen))
            if hi and origen >= hi:
                origen = lo                   # past the end there are no frames: wrap to the loop start
            self.origen = origen
            self.epoca += 1
            self._forma = None
            self._cola.clear()
            self._cv.notify_all()
            proc = self._proc                 # read under the lock: later it could be the new epoch's process
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass

    def tiempo_medio(self, pts):
        """Position in the file (seconds) of the frame of the current epoch with that pts."""
        lo, hi = self.region if self.region else (0.0, self.duracion)
        forma = self._forma
        if forma is not None and forma[0] == "pingpong":
            _, lo, n = forma
            k = int(round((self.origen - lo + pts) * self.fps))
            return lo + video_loop.reflect(max(0, k), n) / self.fps
        if not hi or hi <= lo:
            return self.origen + pts
        p = self.origen + pts
        if p < hi:
            return p                        # the first pass may start before `lo`
        if forma is not None:               # crossfade: the next passes start after the dissolved head
            lo = lo + forma[3]
        return lo + (p - hi) % (hi - lo)

    def _cancelado(self):
        return self._parar or self._epoca_prod != self.epoca

    def cola_vacia(self):
        with self._cv:
            return not self._cola

    def esperar(self, n=1, timeout=5.0):
        """Waits for n frames in the queue (only for tests and startup)."""
        fin = time.monotonic() + timeout
        with self._cv:
            while len(self._cola) < n and not self.error and not self.terminado:
                resto = fin - time.monotonic()
                if resto <= 0:
                    return False
                self._cv.wait(min(0.1, resto))
            return len(self._cola) >= n

    # --- productor (hilo propio) ---
    def _publicar(self, pts, datos, epoca=None):
        with self._cv:
            while len(self._cola) >= self.cola_max and not self._parar and (epoca is None or epoca == self.epoca):
                self._cv.wait()
            if self._parar:
                return False
            if epoca is not None and epoca != self.epoca:
                return False                  # frame from an old era: it is discarded
            self._cola.append((pts, datos))
            self.decodificados += 1
            self._cv.notify_all()
            return True

    def _bucle_vivo(self):
        """Capturer: relaunches ffmpeg if the device fails or disconnects; the error is
        cleared as soon as frames start arriving again."""
        try:
            while not self._parar:
                n = 0
                try:
                    for t, datos in self._fotogramas_ffmpeg():
                        if not self._publicar(self._base + t, datos):
                            return
                        n += 1
                        self.error = None
                except OSError as e:
                    self.error = "%s: %s" % (type(e).__name__, e)
                if self._parar:
                    return
                if n == 0:
                    self.error = "cannot open the capturer %s" % self.ruta[len(PREFIJO_V4L2):]
                    _aviso("video %s: %s" % (self.ruta, self.error))
                self._base += n / self.fps + 1.0
                with self._cv:
                    self._cv.wait(ESPERA_REINTENTO_CAPTURA)
        finally:
            with self._cv:
                self.terminado = True
                self._cv.notify_all()

    def _bucle(self):
        if self.vivo:
            return self._bucle_vivo()
        try:
            while not self._parar:
                with self._cv:
                    epoca, region, inicio = self.epoca, self.region, self.origen
                    modo, fundido = self.modo, self.fundido
                self._epoca_prod = epoca
                self._base = 0.0
                self.aviso_modo = self._forma = None
                self._descartar()
                lo, hi = region if region else (0.0, self.duracion)
                if modo != "pingpong":
                    self._soltar_vaiven()
                if modo != "crossfade":
                    self._cabecera = None
                if modo == "pingpong" and self._preparar_vaiven(lo, hi):
                    seguir = self._bucle_vaiven(epoca, region, inicio)
                elif modo == "crossfade" and self._preparar_fundido(lo, hi, fundido):
                    seguir = self._bucle_fundido(epoca, region, inicio)
                else:
                    seguir = self._bucle_simple(epoca, region, inicio)
                if not seguir:
                    break
        except Exception as e:
            if not self._parar:
                self.error = "%s: %s" % (type(e).__name__, e)
                _aviso("video %s: %s" % (os.path.basename(self.ruta), self.error))
        finally:
            self._descartar()
            self._soltar_vaiven()
            self._cabecera = None
            with self._cv:
                self.terminado = True
                self._cv.notify_all()

    def _fotogramas(self, inicio, fin):
        generador = self._fotogramas_av if self.backend == "av" else self._fotogramas_ffmpeg
        return generador(inicio, fin)

    def _fin_de_vuelta(self, inicio, hi, ultimo, n):
        """Advances the accumulated time once the pass that started at `inicio` is over."""
        if n == 0:
            raise RuntimeError("video has no frames")
        if hi is not None:
            final = hi
        else:
            final = ultimo + 1.0 / self.fps
            if inicio <= 0.0 and not self._medida:
                self.duracion, self._medida = final, True
            final = self.duracion if self.duracion and self.duracion > inicio else final
        self._base += max(final - inicio, 1.0 / self.fps)
        self.vueltas += 1

    def _bucle_simple(self, epoca, region, inicio):
        """Forward passes until the epoch changes. False when a single pass was asked for."""
        lo, hi = region if region else (0.0, None)
        while not self._parar and epoca == self.epoca:
            fin = hi if hi is not None else self.duracion
            ultimo, n = inicio, 0
            for t, datos in self._fotogramas(inicio, hi):
                if not self._publicar(self._base + max(0.0, t - inicio), datos, epoca):
                    break
                ultimo, n = t, n + 1
                self._anticipar(t, fin, lo, hi)
            if self._parar or epoca != self.epoca:
                return True                   # jump: another era begins
            self._fin_de_vuelta(inicio, hi, ultimo, n)
            inicio = lo
            if not self.bucle:
                return False
            # A one-shot keeps the last texture visible. Sleep until a
            # seek, replay, loop toggle or close wakes the producer.
            with self._cv:
                while not self.repeat and not self._cancelado():
                    self._cv.wait()
        return True

    # --- ping-pong ---
    def _preparar_vaiven(self, lo, hi):
        """True if the region can be held in memory; if not, says why in aviso_modo."""
        if not hi or hi <= lo:
            self.aviso_modo = "Ping-pong needs a clip with a known duration: playing as Loop"
            return False
        if self._vaiven is not None and self._vaiven[0] == (lo, hi):
            return True
        self._soltar_vaiven()
        cuadros = int((hi - lo) * self.fps + 1.5)          # one spare for rounding
        nbytes = self.ancho * self.alto * 4 * cuadros
        if nbytes > video_loop.PINGPONG_CAP + self.ancho * self.alto * 4:
            self.aviso_modo = ("Ping-pong holds at most %.1f s of this clip: playing as Loop (trim it shorter)"
                               % video_loop.pingpong_limit(self.ancho, self.alto, self.fps))
            return False
        if not video_loop.BUDGET.reserve(nbytes):
            self.aviso_modo = "No memory left for another ping-pong clip: playing as Loop"
            return False
        self._vaiven = ((lo, hi), [], nbytes)
        return True

    def _soltar_vaiven(self):
        if self._vaiven is not None:
            video_loop.BUDGET.release(self._vaiven[2])
            self._vaiven = None

    def _bucle_vaiven(self, epoca, region, inicio):
        """Decodes the region once, keeping its frames, then runs them backwards and forwards.
        Like _bucle_simple, returns False only when the producer has nothing else to do."""
        (lo, hi), cuadros, reservado = self._vaiven
        cuadro = self.ancho * self.alto * 4
        k0 = max(0, int(round((inicio - lo) * self.fps)))
        k = k0
        if not cuadros:
            completos = []
            for _t, datos in self._fotogramas(lo, hi):
                completos.append(datos)
                if len(completos) * cuadro > reservado:
                    break                     # longer than announced: stop before the cap
                i = len(completos) - 1
                if i >= k0:
                    self._forma = ("pingpong", lo, len(completos) + 1)    # still going forward
                    if not self._publicar((i - k0) / self.fps, datos, epoca):
                        break
                    k = i + 1
            if self._parar or epoca != self.epoca:
                return True
            if len(completos) * cuadro > reservado:          # carry on from here as a plain loop
                self.aviso_modo = "This clip is longer than it says: playing as Loop"
                self._forma = None
                self._soltar_vaiven()
                del completos[:]
                self._base = (k - k0) / self.fps
                return self._bucle_simple(epoca, region, lo + k / self.fps)
            if not completos:
                raise RuntimeError("video has no frames")
            cuadros.extend(completos)
        total = len(cuadros)
        self._forma = ("pingpong", lo, total)
        while self._publicar((k - k0) / self.fps, cuadros[video_loop.reflect(k, total)], epoca):
            k += 1
            if k % max(1, total - 1) == 0:
                self.vueltas += 1
        return True

    # --- crossfade ---
    def _preparar_fundido(self, lo, hi, fundido):
        if not video_loop.can_blend():
            self.aviso_modo = "Crossfade loop needs numpy: playing as Loop"
            return False
        if not hi or hi <= lo:
            self.aviso_modo = "Crossfade loop needs a clip with a known duration: playing as Loop"
            return False
        n = video_loop.fade_frames(fundido, hi - lo, self.fps)
        if n < 1:
            self.aviso_modo = "The clip is too short to crossfade: playing as Loop"
            return False
        clave = (lo, hi, n)
        if self._cabecera is None or self._cabecera[0] != clave:
            self._cabecera = (clave, [])
        return True

    def _bucle_fundido(self, epoca, region, inicio):
        """Forward passes whose last n frames dissolve into the first n of the region,
        so each pass after the first starts n frames in."""
        clave, cabecera = self._cabecera
        lo, _, n = clave
        hi = region[1] if region else None
        medio = 0.5 / self.fps
        salida = lo + n / self.fps                     # end of the head
        self._forma = ("crossfade", lo, clave[1], n / self.fps)
        if len(cabecera) < n:
            del cabecera[:]
            if inicio > lo + medio:                    # started further in: fetch the head first
                for _t, datos in self._fotogramas(lo, salida):
                    cabecera.append(datos)
                    if len(cabecera) == n or self._cancelado():
                        break
        while not self._parar and epoca == self.epoca:
            fin = hi if hi is not None else self.duracion
            cola = fin - n / self.fps                  # first dissolved frame
            ultimo, cuantos = inicio, 0
            for t, datos in self._fotogramas(inicio, hi):
                if len(cabecera) < n and inicio <= lo + medio and lo - medio <= t < salida - medio:
                    cabecera.append(datos)
                k = int(round((t - cola) * self.fps))
                if k >= 0 and len(cabecera) == n:
                    k = min(k, n - 1)
                    datos = video_loop.blend(datos, cabecera[k], (k + 1) / (n + 1))
                if not self._publicar(self._base + max(0.0, t - inicio), datos, epoca):
                    break
                ultimo, cuantos = t, cuantos + 1
                self._anticipar(t, fin, salida, hi)
            if self._parar or epoca != self.epoca:
                break
            self._fin_de_vuelta(inicio, hi, ultimo, cuantos)
            inicio = salida
        return True

    # --- ffmpeg processes ---
    def _lanzar_ffmpeg(self, inicio, fin):
        if self.vivo:
            entrada = ["-fflags", "nobuffer", "-flags", "low_delay", "-f", "v4l2", "-input_format", "mjpeg",
                       "-video_size", "%dx%d" % (CAPTURA_W, CAPTURA_H), "-framerate", "%g" % CAPTURA_FPS,
                       "-i", self.ruta[len(PREFIJO_V4L2):]]
        else:
            entrada = (["-ss", "%.6f" % inicio] if inicio > 0.0 else []) + ["-i", self.ruta]
        limite = ["-t", "%.6f" % max(0.04, fin - inicio)] if fin is not None and not self.vivo else []
        cmd = ["ffmpeg", "-v", "error", "-nostdin"] + entrada + limite + ["-an",
               "-vf", "scale=%d:%d:flags=bilinear,vflip" % (self.ancho, self.alto),
               "-pix_fmt", "rgba", "-f", "rawvideo", "-"]
        return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def _anticipar(self, t, fin, inicio, hasta):
        """ffmpeg takes 0.2 s or more to start: launch the next pass (from `inicio` to
        `hasta`) before this one ends. It waits on its pipe until it is read."""
        if (self.backend != "ffmpeg" or self._previsto is not None or not self.bucle or not self.repeat
                or not fin or t < fin - ANTICIPO_S or self._cancelado()):
            return
        self._previsto = ((inicio, hasta), self._lanzar_ffmpeg(inicio, hasta))

    def _descartar(self):
        previsto, self._previsto = self._previsto, None
        if previsto is not None:
            _cerrar_proceso(previsto[1])

    def _fotogramas_av(self, inicio=0.0, fin=None):
        """(t, RGBA buffer) with t = seconds of the file, from `inicio` and until `fin` (exclusive)."""
        import av
        import numpy as np
        with av.open(self.ruta) as c:
            s = c.streams.video[0]
            ini = float(s.start_time * s.time_base) if s.start_time is not None and s.time_base else 0.0
            if inicio > 0.05:
                try:
                    c.seek(int((inicio + ini) / s.time_base), stream=s, backward=True)
                except Exception:
                    pass                      # without jump: discarded until arrival
            for i, fr in enumerate(c.decode(s)):
                if self._cancelado():
                    return
                t = max(0.0, float(fr.time) - ini) if fr.time is not None else i / self.fps
                if t < inicio - 0.5 / self.fps:
                    continue                  # goes to the requested point from the keyframe
                if fin is not None and t >= fin:
                    return
                arr = fr.to_ndarray(width=self.ancho, height=self.alto, format="rgba")
                # Keep the flipped array as a contiguous flat buffer. PyOpenGL
                # can upload it directly without a second full-frame copy.
                yield t, np.ascontiguousarray(arr[::-1]).reshape(-1)

    def _fotogramas_ffmpeg(self, inicio=0.0, fin=None):
        n = self.ancho * self.alto * 4
        previsto = self._previsto
        if previsto is not None and previsto[0] == (inicio, fin):
            self._previsto, proc = None, previsto[1]
        else:
            self._descartar()
            proc = self._lanzar_ffmpeg(inicio, fin)
        self._proc = proc
        try:
            i = 0
            while not self._cancelado():
                buf = proc.stdout.read(n)
                while buf is not None and 0 < len(buf) < n:     # partial reading of the pipe
                    mas = proc.stdout.read(n - len(buf))
                    if not mas:
                        break
                    buf += mas
                if not buf or len(buf) < n:
                    return
                yield inicio + i / self.fps, buf
                i += 1
        finally:
            _cerrar_proceso(proc)
            self._proc = None


def _cerrar_proceso(proc):
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.stdout.close()
        proc.wait(timeout=2)
    except Exception:
        pass


_AVISOS_LOG = set()


def _aviso(msg):
    if msg not in _AVISOS_LOG:
        _AVISOS_LOG.add(msg)
        decks._log(msg)


class _CaptureLease:
    """Share the latest frame across program and preview without reopening the camera."""

    _cache = {}
    _lock = threading.Lock()

    def __init__(self, ruta, lado, backend):
        self.ruta = ruta
        self.lado = lado
        self.backend = backend
        self._dec = None
        self._state = None
        self._last_frame = None

    def _acquire(self):
        with self._lock:
            if self._dec is not None:
                return self
            entry = self._cache.get(self.ruta)
            if entry is None:
                dec = DecodificadorVideo(self.ruta, self.lado, self.backend)
                dec.iniciar()
                entry = {"dec": dec, "refs": 0, "state": [None]}
                self._cache[self.ruta] = entry
            entry["refs"] += 1
            self._dec = entry["dec"]
            self._state = entry["state"]
        return self

    def iniciar(self):
        if self._dec is None:
            self._acquire()
        return self

    def tomar(self, _position):
        if self._dec is None:
            self._acquire()
        with self._lock:
            fr = self._dec.tomar(float("inf"))
            if fr is not None:
                self._state[0] = fr
            latest = self._state[0]
            if latest is self._last_frame:
                return None
            self._last_frame = latest
            return latest

    def cerrar(self):
        with self._lock:
            entry = self._cache.get(self.ruta)
            if entry is None or entry["dec"] is not self._dec:
                return
            entry["refs"] -= 1
            if entry["refs"] <= 0:
                entry["dec"].cerrar()
                del self._cache[self.ruta]
            self._dec = None
            self._state = None
            self._last_frame = None

    def __getattr__(self, name):
        if self._dec is None:
            self._acquire()
        return getattr(self._dec, name)


class VideoCanal:
    """A video ready to use as a texture: decoder + own GL RGBA8 texture that updates
    (glTexSubImage2D) only when a new frame arrives.

    Clock: starts with the first call to update() and advances with `ahora`; if the
    decoder runs out of frames, the clock waits (see module docstring)."""

    def __init__(self, gl, nombre=None, lado=LADO_VIDEO, backend=None, filtro="lineal", borde="sujeto", ruta=None):
        self.gl = gl
        self.nombre = nombre
        if ruta is not None:
            nombre = nombre or os.path.basename(ruta)
        elif catalog.es_captura(nombre):
            ruta = PREFIJO_V4L2 + catalog.dispositivo_captura(nombre)
        elif nombre:
            ruta = catalog.ruta_asset("videos", os.path.splitext(nombre)[0] if os.path.splitext(nombre)[1].lower()
                                      in catalog.EXT_VIDEO else nombre)
        else:
            videos = catalog.listar_assets()["videos"]
            nombre = next(iter(videos), None)
            ruta = videos.get(nombre)
        if ruta is None:
            raise FileNotFoundError("video %r does not exist in assets/" % (self.nombre or "(ninguno)"))
        self.nombre = nombre
        if str(ruta).startswith(PREFIJO_V4L2):
            self.dec = _CaptureLease(ruta, lado, backend)
        else:
            self.dec = DecodificadorVideo(ruta, lado, backend, cola=COLA_VIDEO_FICHERO)
        try:
            self.ancho, self.alto = self.dec.ancho, self.dec.alto
            self.filtro, self.borde = filtro, borde
            self.tex = subir_rgba(gl, bytes((0, 0, 0, 255)) * (self.ancho * self.alto), self.ancho, self.alto,
                                  "lineal" if filtro == "mipmap" else filtro, borde)
            self.dec.iniciar()
        except Exception:
            self.dec.cerrar()
            raise
        self._t0 = None
        self._ultimo = None
        self._ep = 0                # epoch of the decoder whose clock we follow
        self._primero = False       # after a jump: the clock aligns with the first frame
        self.pausa = False          # freezes the clock (vhold)
        self.pts = 0.0              # pts of the displayed frame
        self.mostrados = 0
        self._motion = None
        self._motion_power = 0.0
        self._motion_t = None
        if getattr(self.dec, "vivo", False):
            from camera_motion import MotionTracker
            self._motion = MotionTracker()

    @property
    def tiempo(self):
        """Position in the file of the displayed frame (seconds)."""
        return self.dec.tiempo_medio(self.pts)

    def actualizar(self, ahora, *, position=None):
        """Uploads the frame that touches (if there is a new one). True if the texture changed."""
        gl = self.gl
        if self._t0 is None:
            self._t0 = ahora
            self._ultimo = ahora
        ep = getattr(self.dec, "epoca", 0)
        if ep != self._ep:                                # jump or region change: new clock
            self._ep, self._primero = ep, True
            self._t0 = self._ultimo = ahora
            self.pts = 0.0
        if self.pausa and not self._primero:
            self._t0 += ahora - self._ultimo              # clock frozen
        if position is not None:
            fr = self.dec.tomar(position)
            if fr is not None:
                self._primero = False
        elif self._primero:
            fr = self.dec.tomar_primero(ep)
            if fr is not None:
                self._primero = False
                self._t0 = ahora - (0.0 if self.pausa else fr[0])
        else:
            pos = float("inf") if getattr(self.dec, "vivo", False) else ahora - self._t0     # in Perform: always the last one
            fr = self.dec.tomar(pos)
        if fr is None:
            if position is None and self.dec.cola_vacia() and not self.dec.terminado:
                self._t0 += ahora - self._ultimo          # the decoder goes behind: clock on pause
            self._ultimo = ahora
            if self._motion is not None and (self._motion_t is None or ahora - self._motion_t > 0.8):
                self._motion_power = 0.0
            return False
        self._ultimo = ahora
        self.pts, datos = fr
        if self._motion is not None:
            try:
                self._motion_power = float(self._motion.update(datos, self.ancho, self.alto, ahora))
                self._motion_t = ahora
            except Exception:
                pass
        t2d = _k(gl, "GL_TEXTURE_2D")
        gl.glBindTexture(t2d, self.tex)
        gl.glTexSubImage2D(t2d, 0, 0, 0, self.ancho, self.alto, _k(gl, "GL_RGBA"),
                           _k(gl, "GL_UNSIGNED_BYTE"), datos)
        gl.glBindTexture(t2d, 0)
        self.mostrados += 1
        return True

    def estado(self, detalle=False):
        """Video data. Without `detalle`, only changes when changing video: the Renderer publishes the
        state of the decks on each change, and the position would change on each frame."""
        d = self.dec
        info = {"video": self.nombre, "backend": d.backend, "ancho": self.ancho, "alto": self.alto,
                "fps": round(d.fps, 3), "duracion": round(d.duracion, 3) if d.duracion else None}
        if detalle:
            info.update(posicion=round(self.tiempo, 3), vueltas=d.vueltas, mostrados=self.mostrados)
        if self._motion is not None:
            info["motion"] = round(self._motion_power, 3)
        info["motionHealthy"] = self._motion_t is not None and self._ultimo is not None and self._ultimo - self._motion_t < .8 and not d.error
        if d.error:
            info["error"] = d.error
        return info

    def cerrar(self):
        self.dec.cerrar()
        decks._borrar(self.gl, "Textures", self.tex)
        self.tex = None


# ---------------------------------------------------------------------------
# "texture" and "live" deck sources
# ---------------------------------------------------------------------------

FS_AJUSTE = """#version 300 es
precision highp float;
precision highp sampler2D;
uniform highp sampler2D img;
uniform vec3 iResolution;
uniform vec2 tam;
uniform int keymode;       // 0 off (opaque), 1 chroma key, 2 luma key
uniform vec3 keycol;       // key colour (chroma)
uniform vec4 keyp;         // x tolerance, y softness, z spill suppression, w invert (0/1)
out vec4 fragColor;
vec2 cbcr(vec3 c) {
    return vec2(-0.169 * c.r - 0.331 * c.g + 0.5 * c.b, 0.5 * c.r - 0.419 * c.g - 0.081 * c.b);
}
void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * (iResolution.xy - tam)) / tam;
    vec3 c = vec3(0.0);
    float a = keymode == 0 ? 1.0 : 0.0;
    if (all(greaterThanEqual(uv, vec2(0.0))) && all(lessThanEqual(uv, vec2(1.0)))) {
        vec4 t = texture(img, uv);
        vec3 s = t.rgb;                    // key on the straight colour, not on the premultiplied one
        float k = 1.0;
        if (keymode == 1) {
            // distance in the CbCr plane: independent of brightness, so shadows on the screen still key
            float d = distance(cbcr(s), cbcr(keycol));
            k = smoothstep(keyp.x, keyp.x + max(keyp.y, 1e-4), d);
            float near = 1.0 - smoothstep(keyp.x, keyp.x + 0.3, d);
            s = mix(s, vec3(dot(s, vec3(0.299, 0.587, 0.114))), keyp.z * near);   // spill: pull the tint out
        } else if (keymode == 2) {
            k = smoothstep(keyp.x, keyp.x + max(keyp.y, 1e-4), dot(s, vec3(0.299, 0.587, 0.114)));   // dark goes transparent
        }
        if (keymode != 0 && keyp.w > 0.5) k = 1.0 - k;
        a = k * t.a;                       // the source's own alpha still counts
        c = s;                             // straight colour + alpha, like every deck (the compositor weights by alpha)
    }
    fragColor = vec4(c, a);
}
"""

KEY_OFF, KEY_CHROMA, KEY_LUMA = 0, 1, 2
_KEY_MODOS = {"off": KEY_OFF, "chroma": KEY_CHROMA, "luma": KEY_LUMA}


def _hsv_rgb(h, s, v):
    h = (h % 1.0) * 6.0
    i = int(h)
    f = h - i
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i % 6]


def clave_uniformes(params):
    """(mode, (r, g, b), (tolerance, softness, spill, invert)) of the key* params of the deck.
    Without `key` (or `off`), the deck is opaque, as always."""
    modo = _KEY_MODOS.get(str(params.get("key", "off")), KEY_OFF)

    def num(k, defecto, lo, hi):
        try:
            x = float(params.get(k, defecto))
        except (TypeError, ValueError):
            return defecto
        return min(max(x, lo), hi) if x == x else defecto        # NaN would reach int() / the GPU
    return (modo, _hsv_rgb(num("key_hue", 0.333, 0.0, 1.0), 1.0, 1.0),
            (num("key_tol", 0.15, 0.0, 1.0), num("key_soft", 0.1, 0.0, 1.0),
             num("key_spill", 0.5, 0.0, 1.0), 1.0 if params.get("key_invert") else 0.0))


class _DeckPantalla(decks.DeckSource):
    """Base of "texture" and "live": a full-screen texture with cover/contain adjustment and,
    if there is nothing to show, the usual discrete marker (the deck never stays black
    without explanation: the reason is in state())."""

    nombre = "?"

    def init(self, gl, w, h):
        self.gl = gl
        self.ancho, self.alto = w, h
        usar_gl(gl)
        self._prog = decks.compilar_programa(gl, decks.VERTICE_PANTALLA, FS_AJUSTE)
        self._loc = {n: gl.glGetUniformLocation(self._prog, n) for n in ("img", "iResolution", "tam", "keymode", "keycol", "keyp")}
        self._marcador = None
        self._error = None
        self._aviso_log = None

    def release(self):
        prog = getattr(self, "_prog", None)
        if prog is not None:
            try:
                self.gl.glDeleteProgram(prog)
            except Exception:
                pass
            self._prog = None
        if getattr(self, "_marcador", None) is not None:
            self._marcador.release()
            self._marcador = None

    def _falla(self, msg):
        self._error = msg
        if self._aviso_log != msg:
            self._aviso_log = msg
            decks._log("%s: %s" % (self.nombre, msg))

    def _dibujar_marcador(self, ctx):
        if self._marcador is None:
            self._marcador = decks.Marcador()
            self._marcador.init(self.gl, self.ancho, self.alto)
        self._marcador.render(ctx)

    def _dibujar(self, ctx, tex, iw, ih, ajuste, params=None):
        gl = self.gl
        modo, col, kp = clave_uniformes(params or {})
        tw, th = encajar(iw, ih, ctx.ancho, ctx.alto, ajuste)
        gl.glUseProgram(self._prog)
        gl.glActiveTexture(_k(gl, "GL_TEXTURE0"))
        gl.glBindTexture(_k(gl, "GL_TEXTURE_2D"), tex)
        gl.glUniform1i(self._loc["img"], 0)
        gl.glUniform3f(self._loc["iResolution"], float(ctx.ancho), float(ctx.alto), 1.0)
        gl.glUniform2f(self._loc["tam"], tw, th)
        gl.glUniform1i(self._loc["keymode"], modo)
        gl.glUniform3f(self._loc["keycol"], *col)
        gl.glUniform4f(self._loc["keyp"], *kp)
        ctx.dibujar()
        gl.glBindTexture(_k(gl, "GL_TEXTURE_2D"), 0)

    @staticmethod
    def _ajuste(params):
        return "contain" if str(params.get("fit", "cover")) == "contain" else "cover"


def frac_fundido(valor):
    """Seconds of the loop dissolve from a parameter value."""
    try:
        x = float(valor)
    except (TypeError, ValueError):
        return video_loop.FADE_DEFAULT
    return min(max(x, video_loop.FADE_MIN), video_loop.FADE_MAX) if x == x else video_loop.FADE_DEFAULT


@decks.register("texture")
class TextureDeck(_DeckPantalla):
    """An image from assets/ (param `image`; if it doesn't exist, the first one) to full screen.
    Param `fit`: cover (default) or contain."""

    nombre = "texture"

    def init(self, gl, w, h):
        super().init(gl, w, h)
        self._imagen = None

    def render(self, ctx):
        params = ctx.params
        nombre = str(params.get("image") or "")
        try:
            if not nombre or nombre not in catalog.nombres_imagen():
                imagenes = catalog.nombres_imagen()
                if not imagenes:
                    raise FileNotFoundError("no images in assets/")
                nombre = imagenes[0]
            img = cargar_imagen(nombre, self.gl, filtro="mipmap", borde="sujeto", vflip=True)
        except Exception as e:
            self._imagen = None
            self._falla(str(e))
            self._dibujar_marcador(ctx)
            return None
        self._error = self._aviso_log = None
        self._imagen = (nombre, img.ancho, img.alto)
        self._dibujar(ctx, img.tex, img.ancho, img.alto, self._ajuste(params), params)
        return None

    def estado(self):
        info = {"imagen": self._imagen[0] if self._imagen else None, "error": self._error}
        if self._imagen:
            info["ancho"], info["alto"] = self._imagen[1], self._imagen[2]
        info["cache_bytes"] = _cache.bytes_usados
        return info


@decks.register("live")
class LiveDeck(_DeckPantalla):
    """A video from assets/ (param `video`; if it doesn't exist, the first one) to full screen,
    in loop. Without PyAV or ffmpeg, it displays the marker and says it in status(). Param `fit`."""

    nombre = "live"

    def init(self, gl, w, h):
        super().init(gl, w, h)
        self._video = None
        self._pedido = None
        self._aviso = None
        self._reintento = 0.0
        self._reiniciar_control()

    def _reiniciar_control(self):
        self._sync_video = None
        self._region = None          # (a, b) in seconds applied to the decoder
        self._clip_revision = None
        self._vpos = None            # ultimo vpos visto (None: aun no)
        self._vrestart = False
        self._salto = -1e9           # instant of the last reposition (rhythm limit)
        self._forma = ("loop", video_loop.FADE_DEFAULT)      # loop mode applied to the decoder

    def release(self):
        if getattr(self, "_video", None) is not None:
            self._video.cerrar()
            self._video = None
        super().release()

    def _abrir(self, nombre, ahora, ruta=None):
        pedido = (nombre, ruta)
        if self._pedido == pedido and (self._video is not None or ahora < self._reintento):
            return
        if self._video is not None:
            self._video.cerrar()
            self._video = None
        self._pedido = pedido
        try:
            self._video = VideoCanal(self.gl, nombre or None, ruta=ruta)
            self._reiniciar_control()
            self._aviso = self._error = self._aviso_log = None
        except SinDecodificador as e:
            self._aviso = str(e)
            self._falla("video: " + str(e))
            self._reintento = ahora + 5.0
        except Exception as e:
            self._falla(str(e))
            self._reintento = ahora + 5.0

    def render(self, ctx):
        params = ctx.params
        clip = params.get("clip")
        ruta = params.get("_clip_path")
        if clip and not ruta:
            if self._video is not None:
                self._video.cerrar()
                self._video = None
            self._pedido = None
            self._falla("Clip not found " + clip)
            self._dibujar_marcador(ctx)
            return None
        self._abrir(clip or str(params.get("video") or ""), ctx.ahora, ruta)
        v = self._video
        if v is None:
            self._dibujar_marcador(ctx)
            return None
        if params.get("_musical_clip") and hasattr(v.dec, "set_repeat"):
            v.dec.set_repeat(True)
        if not self._play_musical(v, ctx):
            if self._sync_video is not None:
                v.dec.reposicionar(v.tiempo, None)
                self._reiniciar_control()
            self._controlar(v, params, ctx.ahora)
            v.actualizar(ctx.tiempo if clip else ctx.ahora)
        if v.dec.error:
            self._falla("video: " + v.dec.error)
        self._dibujar(ctx, v.tex, v.ancho, v.alto, self._ajuste(params), params)
        return None

    def _play_musical(self, video, ctx):
        """Advance a managed clip against beat time rather than the render clock."""
        pad = ctx.params.get("_musical_clip")
        decoder = video.dec
        if not pad or not decoder.duracion or getattr(decoder, "vivo", False):
            return False
        duration = decoder.duracion
        start, end = pad["vin"] * duration, pad["vout"] * duration
        minimum = 1.0 / max(decoder.fps, 1)
        if end - start < minimum:
            start, end = 0.0, duration
        span = end - start
        beats = pad["beats"] if pad["clockEnabled"] else 0.0
        beat = pad["beat"]
        repeat = pad["stutter"] if pad["clockEnabled"] else None
        key = (pad["revision"], beats, tuple(repeat.values()) if repeat else None, start, end)
        state = self._sync_video
        video.pausa = bool(ctx.params.get("vhold", False))
        if hasattr(decoder, "set_modo"):
            decoder.set_modo("loop")          # pads follow the beat clock: always a plain loop
        scale = span / beats if beats else 60 / pad["bpm"]
        if state is None or state["key"] != key or (beats or repeat) and beat < state["beat"]:
            region = (start, end)
            if repeat:
                window = min(span, max(minimum, repeat["beats"] * scale))
                point = start + repeat["start"] * scale % span if beats else video.tiempo
                point = min(end - window, max(start, point))
                region = (point, point + window)
                origin = point + max(0.0, beat - repeat["start"]) * scale % window
            elif beats:
                origin = start + beat * scale % span
            else:
                origin = min(end, max(start, video.tiempo)) if state and state["key"][0] == key[0] else start
            decoder.reposicionar(origin, region)
            state = self._sync_video = {"key": key, "origin": beat, "beat": beat, "position": 0.0}
        if beats or repeat:
            if not video.pausa:
                if repeat and not beats:
                    state["position"] += max(0.0, beat - state["beat"]) * scale
                else:
                    state["position"] = max(0.0, (beat - state["origin"]) * scale)
            video.actualizar(ctx.ahora, position=state["position"])
        else:
            video.actualizar(ctx.ahora)
        state["beat"] = beat
        return True

    SALTO_MIN = 0.12                 # s between repositioned: a quick CC does not restart the decoder every frame
    REGION_MIN = 0.1                 # s: a shorter region is ignored (the entire file is played)

    def _controlar(self, v, params, ahora):
        """Loop of region (vin..vout), jump (vpos), reset (vrestart) and pause (vhold)
        over the video. Fractions of the duration: a MIDI CC (0..1) covers them whole.
        Without touching anything the video loops the entire file as always."""
        dec = v.dec
        v.pausa = bool(params.get("vhold", False))
        dur = dec.duracion
        if getattr(dec, "vivo", False) or not hasattr(dec, "reposicionar"):
            return
        revision = params.get("_clip_revision", 0)
        launch = self._clip_revision is not None and revision != self._clip_revision
        repeat = bool(params.get("vloop", True))
        if hasattr(dec, "set_repeat"):
            # Flush any frames already queued from the next pass.
            launch |= dec.repeat and not repeat
            dec.set_repeat(repeat)
        if not dur:
            if launch:
                dec.reposicionar()
            self._clip_revision = revision
            return
        def frac(k, defecto):
            try:
                x = float(params.get(k, defecto))
            except (TypeError, ValueError):
                return defecto
            return min(max(x, 0.0), 1.0) if x == x else defecto     # NaN != NaN would jump every frame
        vin, vout = frac("vin", 0.0), frac("vout", 1.0)
        region = (vin * dur, vout * dur) if (vout - vin) * dur >= self.REGION_MIN else None
        if region is not None and vin <= 0.0 and vout >= 1.0:
            region = None
        vpos = frac("vpos", 0.0)
        restart = bool(params.get("vrestart", False))
        if self._vpos is None:                       # first read: only remembered
            self._vpos = vpos
        forma = self._forma
        if hasattr(dec, "set_modo"):
            modo = str(params.get("vmode", "loop"))
            if modo not in video_loop.MODES or not repeat:           # a single pass is always forward
                modo = "loop"
            segundos = frac_fundido(params.get("vfade")) if modo == "crossfade" else video_loop.FADE_DEFAULT
            forma = (modo, segundos)
        origen = None
        if launch or (restart and not self._vrestart):
            origen = region[0] if region else 0.0
        elif vpos != self._vpos:
            origen = vpos * dur
        elif region != self._region or forma != self._forma:
            if region is None:
                origen = v.tiempo                    # without region: continues from where it was
            else:
                t = v.tiempo
                origen = t if region[0] <= t < region[1] else region[0]
        if origen is None:
            self._clip_revision = revision
            self._vrestart = restart
            return
        if not launch and ahora - self._salto < self.SALTO_MIN:
            return                                   # is applied in a subsequent frame
        self._salto = ahora
        self._clip_revision = revision
        self._vpos, self._vrestart, self._region = vpos, restart, region
        if forma != self._forma:
            self._forma = forma
            dec.set_modo(*forma)
        dec.reposicionar(origen, region)

    def estado(self):
        info = self._video.estado() if self._video else {}
        aviso = self._aviso or getattr(self._video and self._video.dec, "aviso_modo", None)
        if aviso:
            info["aviso"] = aviso
        if self._error and not info.get("error"):
            info["error"] = self._error
        return info


# ---------------------------------------------------------------------------
# Channels of a Shadertoy shader: preamble and pass plan
# ---------------------------------------------------------------------------

_MARCA_PREAMBULO = "uniform bool blackout;\n"


def preambulo_canales(tipos, contornos=None):
    """Shadertoy preamble of decks.py + iChannel0..3 (types: 4 of "sampler2D"|"samplerCube"),
    iChannelResolution/Time, iTimeDelta and iDate. Sampler in highp: in GLES 3 the default is lowp.
    `contornos`: number of the channel with the contour field, which also brings its helper functions."""
    base = decks._PREAMBULO_SHADERTOY
    if _MARCA_PREAMBULO not in base:
        raise RuntimeError("the Shadertoy preamble of decks.py changed: update decks_texture")
    extra = ("precision highp sampler2D;\nprecision highp samplerCube;\n"
             "uniform float iTimeDelta;\nuniform vec4 iDate;\n"
             + "".join("uniform %s iChannel%d;\n" % (t, i) for i, t in enumerate(tipos))
             + "uniform vec3 iChannelResolution[4];\nuniform float iChannelTime[4];\n"
             + (contour_field.helpers(contornos) if contornos is not None else ""))
    return base.replace(_MARCA_PREAMBULO, _MARCA_PREAMBULO + extra, 1)


class _Pasada:
    def __init__(self, nombre, codigo, canales):
        self.nombre = nombre
        self.codigo = codigo
        self.canales = canales            # {0..3: spec declarado}
        self.tipos = ["samplerCube" if canales.get(i, {}).get("tipo") == "cubo" else "sampler2D"
                      for i in range(4)]
        self.contornos = next((i for i, spec in canales.items() if spec["tipo"] == "contornos"), None)
        self.prog = None
        self.locs = {}


class _Buffer:
    """Two FBO textures (ping-pong): `cur` is the last complete frame; each frame
    is written to 1 - cur and then cur becomes that."""

    def __init__(self):
        self.tex = [None, None]
        self.fbo = [None, None]
        self.cur = 0


class Plan:
    """Passes (buffers A..D + image) of a shader with channels. decks.Neon uses it with three
    calls: passes(ctx, neon) before the final pass, link(ctx, loc) just before
    drawing it and unlink() after; release() when releasing it."""

    def __init__(self, gl, ancho, alto, ident, decl):
        self.gl = gl
        self.ancho, self.alto = int(ancho), int(alto)
        self.ident = ident
        self.decl = decl
        self.orden = decl["orden"]
        self.pasada = {n: _Pasada(n, p["codigo"], p["canales"]) for n, p in decl["pasadas"].items()}
        self.buffers = {}
        self.formato = None
        self.iframe = 0
        self.avisos = []
        self._n = 0
        self._tiempo_prev = None
        self._dt = 0.0
        self._neutra = None
        self._neutra_cubo = None
        self._videos = {}                 # nombre -> VideoCanal
        self._video_fallos = {}           # name -> instant of the failure
        self._muestreos = {}              # (target, tex) -> (filter, edge) already applied
        self._enlazados = []
        self._campo = (contour_field.ContourField(gl)
                       if any(p.contornos is not None for p in self.pasada.values()) else None)
        self._drawn_by_fingers = any("iTouch" in p.codigo for p in self.pasada.values())     # see touch.py
        self._wiped = 0

    # --- compilation ---
    def compilar(self):
        """Compiles the programs of all passes. The buffer ones stay in the plan; the final pass one is
        returned (it owns and deletes decks.Neon). If something fails, it does not leave garbage."""
        gl = self.gl
        creados = []
        try:
            for nombre in self.orden:
                p = self.pasada[nombre]
                fs = preambulo_canales(p.tipos, p.contornos) + p.codigo + "\n"
                prog = decks.compilar_programa(gl, decks.VERTICE_PANTALLA, fs)
                creados.append(prog)
                if nombre != "imagen":
                    p.prog = prog
        except Exception:
            for prog in creados:
                gl.glDeleteProgram(prog)
            for p in self.pasada.values():
                p.prog = None
            raise
        return creados[-1]

    # --- recursos GL ---
    def _crear_objetivo(self, interno, tipo):
        gl = self.gl
        t2d = _k(gl, "GL_TEXTURE_2D")
        tex = _ent(gl.glGenTextures(1))
        gl.glBindTexture(t2d, tex)
        gl.glTexImage2D(t2d, 0, interno, self.ancho, self.alto, 0, _k(gl, "GL_RGBA"), tipo, None)
        aplicar_muestreo(gl, t2d, "lineal", "sujeto", False)
        gl.glBindTexture(t2d, 0)
        fbo = _ent(gl.glGenFramebuffers(1))
        gl.glBindFramebuffer(_k(gl, "GL_FRAMEBUFFER"), fbo)
        gl.glFramebufferTexture2D(_k(gl, "GL_FRAMEBUFFER"), _k(gl, "GL_COLOR_ATTACHMENT0"), t2d, tex, 0)
        estado = gl.glCheckFramebufferStatus(_k(gl, "GL_FRAMEBUFFER"))
        if estado != _k(gl, "GL_FRAMEBUFFER_COMPLETE"):
            decks._borrar(gl, "Framebuffers", fbo)
            decks._borrar(gl, "Textures", tex)
            raise RuntimeError("FBO incompleto (0x%x)" % int(estado))
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        gl.glClear(_k(gl, "GL_COLOR_BUFFER_BIT"))
        return fbo, tex

    def _crear_buffers(self):
        gl = self.gl
        formatos = [("RGBA16F", _k(gl, "GL_RGBA16F"), _k(gl, "GL_HALF_FLOAT")),
                    ("RGBA8", _k(gl, "GL_RGBA8"), _k(gl, "GL_UNSIGNED_BYTE"))]
        if self.formato is not None:
            formatos = [f for f in formatos if f[0] == self.formato]
        nombres = [n for n in self.orden if n != "imagen"]
        ultimo = None
        for etiqueta, interno, tipo in formatos:
            try:
                for n in nombres:
                    b = self.buffers[n] = _Buffer()
                    for i in range(2):
                        b.fbo[i], b.tex[i] = self._crear_objetivo(interno, tipo)
                self.formato = etiqueta
                if etiqueta != "RGBA16F":
                    self._avisar("buffers in RGBA8: the context cannot render to half float")
                return
            except Exception as e:
                ultimo = e
                self._liberar_buffers()
        raise RuntimeError("could not create buffers: %s" % ultimo)

    def _liberar_buffers(self):
        gl = self.gl
        for b in self.buffers.values():
            for i in range(2):
                decks._borrar(gl, "Framebuffers", b.fbo[i])
                decks._borrar(gl, "Textures", b.tex[i])
        self.buffers = {}
        self._muestreos = {}

    def _textura_neutra(self, cubo=False):
        gl = self.gl
        if not cubo:
            if self._neutra is None:
                self._neutra = subir_rgba(gl, bytes((0, 0, 0, 255)), 1, 1)
            return self._neutra
        if self._neutra_cubo is None:
            self._neutra_cubo = CacheImagenes._subir_cubo(gl, [bytes((0, 0, 0, 255))] * 6, 1, "lineal", "sujeto")
        return self._neutra_cubo

    def _avisar(self, msg):
        if msg not in self.avisos and len(self.avisos) < 8:
            self.avisos.append(msg)
            decks._log("%s: %s" % (self.ident, msg))

    # --- channel resolution ---
    def _spec(self, pasada, i, ctx, es_imagen):
        spec = pasada.canales.get(i)
        if es_imagen or (self.ident == 'diffusion_garden' and i == 1 and ctx.params.get('mask_strength', 0) > 0.0):
            valor = str(ctx.params.get("ch%d" % i, "auto") or "auto")
            if valor != "auto":
                try:
                    nuevo = catalog.parsear_canal(valor)
                except ValueError as e:
                    self._avisar("ch%d: %s" % (i, e))
                else:
                    if pasada.tipos[i] == "samplerCube" or nuevo["tipo"] == "cubo":
                        self._avisar("ch%d cannot replace a cube: the declared value is kept" % i)
                    else:
                        spec = nuevo
        return spec

    def _video(self, nombre):
        v = self._videos.get(nombre)
        if v is not None:
            return v
        t = self._video_fallos.get(nombre)
        if t is not None and time.monotonic() - t < 5.0:
            return None
        try:
            v = self._videos[nombre] = VideoCanal(self.gl, nombre)
            self._video_fallos.pop(nombre, None)
            return v
        except SinDecodificador as e:
            self._avisar("video: %s (the channel turns black)" % e)
        except Exception as e:
            self._avisar("video %s: %s" % (nombre, e))
        self._video_fallos[nombre] = time.monotonic()
        return None

    def _canal(self, pasada, i, ctx, es_imagen):
        """(objetivo, textura, ancho, alto, tiempo, (filtro, borde) a aplicar o None)."""
        gl = self.gl
        t2d = _k(gl, "GL_TEXTURE_2D")
        spec = self._spec(pasada, i, ctx, es_imagen)
        neutro = (t2d, self._textura_neutra(), 0.0, 0.0, 0.0, None)
        if not spec or spec["tipo"] == "ninguno":
            if pasada.tipos[i] == "samplerCube":
                return (_k(gl, "GL_TEXTURE_CUBE_MAP"), self._textura_neutra(True), 0.0, 0.0, 0.0, None)
            return neutro
        tipo = spec["tipo"]
        try:
            if tipo == "textura":
                img = cargar_imagen(spec["nombre"], gl, spec["filtro"], spec["borde"], spec["vflip"])
                return (t2d, img.tex, img.ancho, img.alto, 0.0, None)
            if tipo == "cubo":
                img = _cache.obtener(gl, spec["nombre"], spec["filtro"], spec["borde"], False, cubo=True)
                return (_k(gl, "GL_TEXTURE_CUBE_MAP"), img.tex, img.ancho, img.alto, 0.0, None)
        except Exception as e:
            self._avisar(str(e))
            if tipo == "cubo":
                return (_k(gl, "GL_TEXTURE_CUBE_MAP"), self._textura_neutra(True), 0.0, 0.0, 0.0, None)
            return neutro
        if tipo == "buffer":
            b = self.buffers.get(spec["nombre"])
            if b is None:
                self._avisar("the buffer %s does not exist in this shader" % spec["nombre"])
                return neutro
            return (t2d, b.tex[b.cur], self.ancho, self.alto, 0.0,
                    ("lineal" if spec["filtro"] == "mipmap" else spec["filtro"], spec["borde"]))
        if tipo == "contornos" and self._campo is not None and self._campo.texture:
            return (t2d, self._campo.texture, self._campo.width, self._campo.height, 0.0, None)
        if tipo == "video":
            v = self._video(spec["nombre"])
            if v is None:
                return neutro
            return (t2d, v.tex, v.ancho, v.alto, v.tiempo,
                    ("lineal" if spec["filtro"] == "mipmap" else spec["filtro"], spec["borde"]))
        return neutro

    def _actualizar_videos(self, ctx):
        """Uploads the frame that touches for each video in use and closes those that are no longer used."""
        usados = set()
        for nombre in self.orden:
            p = self.pasada[nombre]
            for i in range(4):
                spec = self._spec(p, i, ctx, nombre == "imagen")
                if spec and spec["tipo"] == "video":
                    usados.add(spec["nombre"])
        for nombre in usados:
            v = self._video(nombre)
            if v is not None:
                v.actualizar(ctx.ahora)
        for nombre in [n for n in self._videos if n not in usados]:
            self._videos.pop(nombre).cerrar()

    # --- uniforms and binding of a pass ---
    def _loc(self, pasada):
        gl = self.gl

        def loc(nombre):
            if nombre not in pasada.locs:
                pasada.locs[nombre] = gl.glGetUniformLocation(pasada.prog, nombre)
            return pasada.locs[nombre]
        return loc

    def _enlazar_pasada(self, pasada, loc, ctx, es_imagen):
        gl = self.gl
        self._enlazados = []
        for i in range(4):
            objetivo, tex, w, h, t, muestreo = self._canal(pasada, i, ctx, es_imagen)
            l_sampler = loc("iChannel%d" % i)
            if l_sampler != -1:
                gl.glActiveTexture(_k(gl, "GL_TEXTURE0") + i)
                gl.glBindTexture(objetivo, tex)
                if muestreo is not None and self._muestreos.get((objetivo, tex)) != muestreo:
                    aplicar_muestreo(gl, objetivo, muestreo[0], muestreo[1], False)
                    self._muestreos[(objetivo, tex)] = muestreo
                gl.glUniform1i(l_sampler, i)
                self._enlazados.append((i, objetivo))
            l = loc("iChannelResolution[%d]" % i)
            if l != -1:
                gl.glUniform3f(l, float(w), float(h), 1.0)
            l = loc("iChannelTime[%d]" % i)
            if l != -1:
                gl.glUniform1f(l, float(t))
        l = loc("iTimeDelta")
        if l != -1:
            gl.glUniform1f(l, self._dt)
        l = loc("iDate")
        if l != -1:
            ahora = time.localtime()
            seg = ahora.tm_hour * 3600 + ahora.tm_min * 60 + ahora.tm_sec
            gl.glUniform4f(l, float(ahora.tm_year), float(ahora.tm_mon - 1), float(ahora.tm_mday), float(seg))

    def _wipe(self, touch):
        """"Clear" on the /touch page: the buffers of a shader that keeps what fingers drew start again at zero."""
        if touch is None or touch.wipe == self._wiped:
            return
        self._wiped = touch.wipe
        gl = self.gl
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        for buffer in self.buffers.values():
            for fbo in buffer.fbo:
                gl.glBindFramebuffer(_k(gl, "GL_FRAMEBUFFER"), fbo)
                gl.glClear(_k(gl, "GL_COLOR_BUFFER_BIT"))

    # --- interface with decks.Neon ---
    def pasadas(self, ctx, neon):
        """Runs buffers A..D (in order) and prepares the frame of the final pass."""
        gl = self.gl
        if self.formato is None and any(n != "imagen" for n in self.orden):
            self._crear_buffers()
        self.iframe = self._n
        self._n += 1
        self._dt = 0.0 if self._tiempo_prev is None else max(0.0, ctx.tiempo - self._tiempo_prev)
        self._tiempo_prev = ctx.tiempo
        self._actualizar_videos(ctx)
        frame = self.iframe
        hay_buffers = False
        try:
            if self._campo is not None:
                try:
                    hay_buffers = self._campo.update(ctx.params.get("_contours"), ctx.ancho / ctx.alto, ctx.dibujar)
                except RuntimeError as e:
                    hay_buffers = True
                    self._avisar("contours: %s" % e)
            if self._drawn_by_fingers:
                self._wipe(ctx.params.get("_touch"))
            for nombre in self.orden:
                if nombre == "imagen":
                    continue
                hay_buffers = True
                p = self.pasada[nombre]
                b = self.buffers[nombre]
                destino = 1 - b.cur
                gl.glBindFramebuffer(_k(gl, "GL_FRAMEBUFFER"), b.fbo[destino])
                decks._fijar_viewport(gl, (0, 0, self.ancho, self.alto))
                gl.glUseProgram(p.prog)
                loc = self._loc(p)
                neon._subir(ctx, loc, frame)
                self._enlazar_pasada(p, loc, ctx, False)
                ctx.dibujar()
                b.cur = destino
        finally:
            if hay_buffers:
                self.desenlazar()
                gl.glBindFramebuffer(_k(gl, "GL_FRAMEBUFFER"), ctx.fbo)
                decks._fijar_viewport(gl, (0, 0, ctx.ancho, ctx.alto))

    def enlazar(self, ctx, loc):
        """Textures and uniforms of the final pass channels (with its program already in use)."""
        self._enlazar_pasada(self.pasada["imagen"], loc, ctx, True)

    def desenlazar(self):
        """Releases the used texture units (the rest of the renderer does not wait for anything bound)."""
        gl = self.gl
        for i, objetivo in self._enlazados:
            gl.glActiveTexture(_k(gl, "GL_TEXTURE0") + i)
            gl.glBindTexture(objetivo, 0)
        if self._enlazados:
            gl.glActiveTexture(_k(gl, "GL_TEXTURE0"))
        self._enlazados = []

    def liberar(self):
        gl = self.gl
        self._liberar_buffers()
        for p in self.pasada.values():
            if p.prog is not None:
                try:
                    gl.glDeleteProgram(p.prog)
                except Exception:
                    pass
                p.prog = None
        for v in self._videos.values():
            v.cerrar()
        self._videos = {}
        if self._campo is not None:
            self._campo.release()
        decks._borrar(gl, "Textures", self._neutra)
        decks._borrar(gl, "Textures", self._neutra_cubo)
        self._neutra = self._neutra_cubo = None
        self.formato = None

    def estado(self):
        info = {
            "pasadas": list(self.orden),
            "formato_buffers": self.formato,
            "canales": {n: {str(i): catalog.texto_canal(s) for i, s in sorted(p.canales.items())}
                        for n, p in self.pasada.items() if p.canales},
        }
        if self._videos:
            info["videos"] = {n: v.estado() for n, v in self._videos.items()}
        if self.avisos:
            info["aviso"] = "; ".join(self.avisos)
        return info


def fabrica(neon, ident, fuente):
    """Hook of decks.Neon (decks.FABRICA_CANALES): None if the shader does not use channels nor
    directives (always path); if not, (plan, program of the final pass). Raises
    RuntimeError if the declaration is invalid or does not compile (Neon keeps the previous shader)."""
    try:
        decl = catalog.analizar_fuente(fuente)
        if not (decl["dirigido"] or decl["usa_canales"]):
            return None
    except Exception as e:                       # never break a shader that doesn't use channels
        decks._log("channels: could not parse %s (%s); compiling as usual" % (ident, e))
        return None
    problemas = catalog.validar(decl)
    if problemas:
        raise RuntimeError("canales: " + "; ".join(problemas))
    usar_gl(neon.gl)
    plan = Plan(neon.gl, neon.ancho, neon.alto, ident, decl)
    try:
        prog = plan.compilar()
    except Exception:
        plan.liberar()
        raise
    return plan, prog


decks.FABRICA_CANALES = fabrica
