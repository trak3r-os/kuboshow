"""Texturas, buffers multipaso y video como iChannel del Shader Desk (tarea 2.2).

Este modulo (cargado por decks.cargar_opcionales via FUENTES_OPCIONALES) aporta tres cosas:

  1. Las fuentes de deck "texture" (una imagen de assets/ a pantalla completa, ajuste cover o
     contain) y "live" (un video de assets/, o captura, a pantalla completa).
  2. La maquinaria de CANALES de los shaders Shadertoy: iChannel0..3 con texturas 2D, cubemaps,
     video y buffers multipaso con realimentacion (Buffer A..D, ping-pong), mas
     iChannelResolution[4], iChannelTime[4], iTimeDelta e iDate. Se engancha a decks.Neon por
     `decks.FABRICA_CANALES` (ver `fabrica`): un shader sin canales NO pasa por aqui y se dibuja
     con exactamente las mismas llamadas GL que antes. La sintaxis con la que un shader declara
     sus canales y pasadas esta en catalog.py (cabeceras `//!`).
  3. `cargar_imagen(nombre)`: textura GL de un asset con cache LRU y presupuesto de memoria,
     reutilizable por otros modulos (capa de eventos, etc.).

IMAGENES. assets/<nombre>.png|.ppm|.jpg se decodifican con Pillow, se reducen a 1024 px de lado
como maximo y se suben RGBA8. Cache LRU global con presupuesto de 64 MB (Raspberry Pi 4 de
1 GB): al pasarse se descartan las menos usadas; las pedidas en el ultimo medio segundo no se
descartan nunca (el presupuesto es blando). Los consumidores deben pedir la textura en cada
fotograma (es un acceso a diccionario) en lugar de guardar su id. Sin vflip la fila 0 de la
textura es la primera fila de la imagen; con vflip=True (por defecto, como Shadertoy) la imagen
queda derecha con v=1 arriba.

VIDEO. assets/<nombre>.mp4 se decodifica a 160-320 px de lado (256 por defecto) en un hilo con
cola de 2 fotogramas: el render nunca espera. Se usa PyAV si esta (python3-av) y, si no, un
subproceso `ffmpeg -f rawvideo` (con ffprobe para las medidas). El reloj del video es el reloj
real (ctx.ahora): si el decodificador va por detras el reloj del video se detiene en vez de
saltar (camara lenta, nunca desfase acumulado). Sin PyAV ni ffmpeg el canal queda negro y el
aviso va a decks.estado()["fuentes"][...]; el show no se cae. El video se reinicia solo al
llegar al final.

CAPTURA HDMI/V4L2 (implementada y probada con una MS2109 en la Pi 4). Una capturadora UVC
aparece como /dev/videoN y se usa como un video mas, con el nombre `captura<N>`: deck live
`video=captura0`, canal de shader `ch0=video:captura0`. El decodificador lanza ffmpeg con
`-f v4l2 -input_format mjpeg -video_size 640x480 -framerate 25` y no repite al llegar a EOF:
si el dispositivo falla o se desconecta, relanza ffmpeg cada ESPERA_REINTENTO_CAPTURA segundos
y la textura se queda en el ultimo fotograma. Los dispositivos se detectan por sysfs al
arrancar (catalog.listar_capturas); solo necesita ffmpeg (sin PyAV).

CANALES DE UN SHADER. Cada pasada declara `//! iChannelN = ...` (catalog.py). En la pasada
final los parametros del desk ch0..ch3 (auto | ninguno | buffer:A..D | textura:<n> | video:<n>)
sustituyen lo declarado; "auto" deja lo declarado. Una pasada que no declara un canal lo deja
negro. Las texturas se muestrean sin conversion de color (valores sRGB tal cual, como
Shadertoy). Los buffers son RGBA16F (si el contexto no puede renderizar en medio flotante,
RGBA8; se anota en estado) a la resolucion de salida, con filtro lineal y borde sujeto salvo
que se declare otra cosa (mipmap en buffer/video se trata como lineal). iFrame de un shader con
canales cuenta desde 0 al arrancarlo. Mientras no se pida otro shader, un cambio de ch0..ch3
no recompila nada.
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
import decks

# ---------------------------------------------------------------------------
# Constantes GL (con valor numerico por si el modulo gl no las expone)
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
# Parametros de muestreo y subida de texturas
# ---------------------------------------------------------------------------

def aplicar_muestreo(gl, objetivo, filtro, borde, mipmaps=True):
    """Filtro y borde de la textura enlazada. filtro: lineal|cercano|mipmap (mipmap solo si la
    textura tiene mipmaps; si no, es lineal). borde: sujeto|repetir."""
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
    """Textura 2D RGBA8 con `datos` (bytes RGBA, fila 0 primero). Devuelve el id."""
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
# Imagenes: decodificacion, cache y cargar_imagen()
# ---------------------------------------------------------------------------

MAX_LADO_IMAGEN = 1024
MAX_PIXELES_FICHERO = 40_000_000
PRESUPUESTO_BYTES = 64 * 1024 * 1024
PROTEGIDA_S = 0.5            # una textura pedida hace menos de esto no se descarta
REINTENTO_FALLO_S = 3.0

Imagen = collections.namedtuple("Imagen", "tex ancho alto")
Imagen.__doc__ = ("Textura GL de un asset: id (propiedad de la cache: no la borres), ancho y alto "
                  "en pixeles de la textura (ya reducida si el fichero era mayor de 1024 px).")


def _pillow():
    try:
        from PIL import Image
    except ImportError:
        raise RuntimeError("falta Pillow (pip install pillow) para cargar imagenes")
    return Image


def decodificar_imagen(ruta, maxlado=MAX_LADO_IMAGEN, vflip=True):
    """(bytes RGBA, ancho, alto) de la imagen, reducida a `maxlado` de lado como maximo.
    Con vflip la fila 0 de los datos es la ULTIMA fila de la imagen (convencion de textura GL
    con v=1 arriba)."""
    Image = _pillow()
    with Image.open(ruta) as im:
        w, h = im.size
        if w * h > MAX_PIXELES_FICHERO:
            raise ValueError("imagen demasiado grande (%dx%d)" % (w, h))
        im = im.convert("RGBA")
        if max(w, h) > maxlado:
            f = maxlado / float(max(w, h))
            remuestreo = getattr(Image, "Resampling", Image).LANCZOS
            im = im.resize((max(1, int(round(w * f))), max(1, int(round(h * f)))), remuestreo)
        datos = im.tobytes("raw", "RGBA", 0, -1 if vflip else 1)
        return datos, im.size[0], im.size[1]


# --- cubemaps a partir de una imagen (equirectangular 2:1, tira 6:1 o una cara repetida) ---

def _equirect_a_caras(arr, lado):
    """6 arrays (lado, lado, 4) uint8 (orden +X -X +Y -Y +Z -Z) desde una imagen
    equirectangular (centro = direccion -Z, arriba = +Y)."""
    import numpy as np
    h, w = arr.shape[:2]
    k = (np.arange(lado) + 0.5) / lado * 2.0 - 1.0
    s, t = np.meshgrid(k, k)                    # s: columna (0..1 -> -1..1), t: fila hacia abajo
    uno = np.ones_like(s)
    # tabla de seleccion de cara de la especificacion GL (sc, tc, ma)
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
    """(lista de 6 bytes RGBA, lado). Por proporcion: 2:1 -> equirectangular; 6:1 -> tira de
    caras +X -X +Y -Y +Z -Z; otra -> el centro cuadrado repetido en las 6 caras."""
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
    """Cache LRU de texturas de imagen con presupuesto de bytes. Ligada a UN contexto GL (el
    objeto `gl` con el que se uso por ultima vez: si cambia, se olvidan las entradas)."""

    def __init__(self, presupuesto=PRESUPUESTO_BYTES, maxlado=MAX_LADO_IMAGEN):
        self.presupuesto = presupuesto
        self.maxlado = maxlado
        self._gl = None
        self._ent = collections.OrderedDict()
        self._fallos = {}
        self.decodificadas = 0            # cuantas imagenes se han subido (para pruebas)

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
            raise FileNotFoundError("la imagen %r no existe en assets/" % nombre)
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
        """Borra las texturas de la cache (todas o las de un asset)."""
        gl = self._gl
        for clave in list(self._ent):
            if nombre is None or clave[1] == nombre:
                self._borrar(gl, clave)
        if nombre is None:
            self._fallos.clear()


_cache = CacheImagenes()
_GL_ACTUAL = None


def usar_gl(gl):
    """Fija el contexto GL por defecto de cargar_imagen() (las fuentes de este modulo lo hacen
    solas al iniciarse)."""
    global _GL_ACTUAL
    _GL_ACTUAL = gl


def cargar_imagen(nombre, gl=None, filtro="lineal", borde="sujeto", vflip=True):
    """Textura GL de assets/<nombre>.png|.ppm|.jpg -> Imagen(tex, ancho, alto).

    `nombre` es el del fichero sin extension (catalog.nombres_imagen() los lista). Hay que
    llamarla con el contexto GL activo (hilo de render). La textura pertenece a la cache: no la
    borres; pidela de nuevo en cada fotograma (barato) en vez de guardar el id. filtro:
    lineal|cercano|mipmap; borde: sujeto|repetir; con vflip (por defecto) la imagen sale derecha
    con v=1 arriba. Lanza FileNotFoundError/RuntimeError si no existe o no se puede decodificar
    (los fallos se recuerdan 3 s para no reintentar en cada fotograma). Una imagen se reduce a
    1024 px de lado; la cache descarta las menos usadas por encima de 64 MB."""
    gl = gl if gl is not None else _GL_ACTUAL
    if gl is None:
        raise RuntimeError("cargar_imagen necesita un contexto GL: pasa gl=... o llama a usar_gl(gl)")
    return _cache.obtener(gl, nombre, filtro, borde, vflip)


def cargar_cubo(nombre, gl=None, filtro="mipmap"):
    """Cubemap GL desde assets/<nombre> (2:1 equirectangular, 6:1 tira o cara unica)."""
    gl = gl if gl is not None else _GL_ACTUAL
    if gl is None:
        raise RuntimeError("cargar_cubo necesita un contexto GL")
    return _cache.obtener(gl, nombre, filtro, "sujeto", False, cubo=True)


def liberar_imagenes(nombre=None):
    """Libera las texturas de la cache de imagenes (todas, o las de un asset)."""
    _cache.liberar(nombre)


def reiniciar_cache(presupuesto=PRESUPUESTO_BYTES):
    """Cache nueva y vacia (pruebas). No borra texturas: sueltalas antes con liberar_imagenes()."""
    global _cache
    _cache = CacheImagenes(presupuesto)
    return _cache


# ---------------------------------------------------------------------------
# Ajuste de una imagen a la pantalla (cover / contain)
# ---------------------------------------------------------------------------

def encajar(iw, ih, w, h, modo="cover"):
    """Tamano (px de salida) con el que se dibuja una imagen iw x ih en una pantalla w x h:
    cover llena la pantalla recortando; contain la deja entera con barras negras."""
    if iw <= 0 or ih <= 0:
        return float(w), float(h)
    escala = max(w / float(iw), h / float(ih)) if modo != "contain" else min(w / float(iw), h / float(ih))
    return iw * escala, ih * escala


# ---------------------------------------------------------------------------
# Video: decodificador en hilo (PyAV o ffmpeg por subproceso)
# ---------------------------------------------------------------------------

LADO_VIDEO = 256
LADO_VIDEO_MIN, LADO_VIDEO_MAX = 160, 320
COLA_VIDEO = 2
PREFIJO_V4L2 = "v4l2:"
CAPTURA_W, CAPTURA_H, CAPTURA_FPS = 640, 480, 25.0    # modo MJPEG que anuncian las capturadoras UVC
ESPERA_REINTENTO_CAPTURA = 2.0


class SinDecodificador(RuntimeError):
    """No hay ni PyAV ni ffmpeg: el video degrada a un canal negro."""


def _hay_modulo(nombre):
    try:
        return importlib.util.find_spec(nombre) is not None
    except (ImportError, ValueError):
        return False


def elegir_backend(forzado=None):
    """"av" | "ffmpeg" | None. La variable SHADERDESK_VIDEO=av|ffmpeg|ninguno lo fuerza."""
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
    """Medidas pares de salida: lado mayor <= lado (acotado a 160..320), sin ampliar."""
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
    """(ancho, alto, fps, duracion_s o None) del video."""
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
    """Decodifica un video en bucle en un hilo y deja fotogramas RGBA (derechos, fila 0 abajo =
    convencion de textura GL con v=1 arriba) en una cola de COLA_VIDEO como maximo; el hilo
    espera cuando esta llena y el consumidor (`tomar`) nunca espera.

    Los tiempos (pts) son acumulados a lo largo de las vueltas: la reproduccion no se
    "reinicia" a ojos del consumidor, solo la posicion (pts % duracion)."""

    def __init__(self, ruta, lado=LADO_VIDEO, backend=None, cola=COLA_VIDEO, bucle=True):
        self.ruta = ruta
        self.vivo = str(ruta).startswith(PREFIJO_V4L2)
        if self.vivo:
            # Capturadora: solo por ffmpeg (-f v4l2), sin sondeo; se pide el modo MJPEG de siempre.
            if not shutil.which("ffmpeg"):
                raise SinDecodificador("la capturadora necesita ffmpeg")
            self.backend = "ffmpeg"
            w, h, self.fps, dur = CAPTURA_W, CAPTURA_H, CAPTURA_FPS, None
            bucle = True
        else:
            self.backend = backend or elegir_backend()
            if self.backend is None:
                raise SinDecodificador("sin PyAV ni ffmpeg: instala python3-av o ffmpeg")
            w, h, self.fps, dur = sondear_video(ruta, self.backend)
        self.ancho, self.alto = _ajustar_lado(w, h, lado)
        self.duracion = dur if dur and dur > 0 else None
        self._medida = False                  # duracion exacta medida al acabar la primera vuelta
        self.cola_max = max(1, int(cola))
        self.bucle = bucle
        self.error = None
        self.vueltas = 0
        self.decodificados = 0
        self.terminado = False
        self._base = 0.0
        self.region = None                    # (a, b) en segundos del archivo; None = archivo entero
        self.origen = 0.0                     # donde empieza la primera pasada de esta epoca
        self.epoca = 0                        # sube con cada reposicionar(): las colas no se mezclan
        self._epoca_prod = 0
        self._cv = threading.Condition()
        self._cola = collections.deque()
        self._parar = False
        self._hilo = None
        self._proc = None

    # --- ciclo de vida ---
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

    # --- consumidor (hilo de render) ---
    def tomar(self, posicion):
        """El ultimo fotograma cuyo pts <= posicion (descarta los anteriores), como
        (pts, bytes), o None si no hay uno nuevo. No espera."""
        with self._cv:
            ultimo = None
            while self._cola and self._cola[0][0] <= posicion:
                ultimo = self._cola.popleft()
            if ultimo is not None:
                self._cv.notify_all()
            return ultimo

    def tomar_primero(self, epoca):
        """El fotograma mas antiguo de la cola de `epoca` (para sincronizar el reloj tras un salto)."""
        with self._cv:
            if epoca != self.epoca or not self._cola:
                return None
            fr = self._cola.popleft()
            self._cv.notify_all()
            return fr

    def reposicionar(self, origen=0.0, region=None):
        """Salta a `origen` (segundos del archivo) y hace bucle sobre `region` = (a, b) o sobre
        el archivo entero si es None. Los pts vuelven a empezar en 0 en la epoca nueva. No hace
        nada con una capturadora."""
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
            self._cola.clear()
            self._cv.notify_all()
            proc = self._proc                 # read under the lock: later it could be the new epoch's process
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass

    def tiempo_medio(self, pts):
        """Posicion en el archivo (segundos) del fotograma de la epoca actual con ese pts."""
        lo, hi = self.region if self.region else (0.0, self.duracion)
        if not hi or hi <= lo:
            return self.origen + pts
        p = self.origen + pts
        return p if p < hi else lo + (p - hi) % (hi - lo)       # the first pass may start before `lo`

    def _cancelado(self):
        return self._parar or self._epoca_prod != self.epoca

    def cola_vacia(self):
        with self._cv:
            return not self._cola

    def esperar(self, n=1, timeout=5.0):
        """Espera a que haya n fotogramas en la cola (solo para pruebas y arranque)."""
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
                self._cv.wait(0.05)
            if self._parar:
                return False
            if epoca is not None and epoca != self.epoca:
                return False                  # fotograma de una epoca vieja: se descarta
            self._cola.append((pts, datos))
            self.decodificados += 1
            self._cv.notify_all()
            return True

    def _bucle_vivo(self):
        """Capturadora: relanza ffmpeg si el dispositivo falla o se desconecta; el error se
        limpia en cuanto vuelven a llegar fotogramas."""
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
                    self.error = "no se puede abrir la capturadora %s" % self.ruta[len(PREFIJO_V4L2):]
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
            fotogramas = self._fotogramas_av if self.backend == "av" else self._fotogramas_ffmpeg
            seguir = True
            while seguir and not self._parar:
                with self._cv:
                    epoca, region, inicio = self.epoca, self.region, self.origen
                self._epoca_prod = epoca
                self._base = 0.0
                while not self._parar and epoca == self.epoca:
                    lo, hi = region if region else (0.0, None)
                    ultimo, n = inicio, 0
                    for t, datos in fotogramas(inicio, hi):
                        if not self._publicar(self._base + max(0.0, t - inicio), datos, epoca):
                            break
                        ultimo, n = t, n + 1
                    if self._parar:
                        return
                    if epoca != self.epoca:
                        break                 # salto: empieza otra epoca
                    if n == 0:
                        raise RuntimeError("el video no tiene fotogramas")
                    if hi is not None:
                        final = hi
                    else:
                        final = ultimo + 1.0 / self.fps
                        if inicio <= 0.0 and not self._medida:
                            self.duracion, self._medida = final, True
                        final = self.duracion if self.duracion and self.duracion > inicio else final
                    self._base += max(final - inicio, 1.0 / self.fps)
                    self.vueltas += 1
                    inicio = lo
                    if not self.bucle:
                        seguir = False
                        break
        except Exception as e:
            if not self._parar:
                self.error = "%s: %s" % (type(e).__name__, e)
                _aviso("video %s: %s" % (os.path.basename(self.ruta), self.error))
        finally:
            with self._cv:
                self.terminado = True
                self._cv.notify_all()

    def _fotogramas_av(self, inicio=0.0, fin=None):
        """(t, bytes) con t = segundos del archivo, desde `inicio` y hasta `fin` (exclusivo)."""
        import av
        import numpy as np
        with av.open(self.ruta) as c:
            s = c.streams.video[0]
            ini = float(s.start_time * s.time_base) if s.start_time is not None and s.time_base else 0.0
            if inicio > 0.05:
                try:
                    c.seek(int((inicio + ini) / s.time_base), stream=s, backward=True)
                except Exception:
                    pass                      # sin salto: se descarta hasta llegar
            for i, fr in enumerate(c.decode(s)):
                if self._cancelado():
                    return
                t = max(0.0, float(fr.time) - ini) if fr.time is not None else i / self.fps
                if t < inicio - 0.5 / self.fps:
                    continue                  # lleva hasta el punto pedido desde el fotograma clave
                if fin is not None and t >= fin:
                    return
                arr = fr.to_ndarray(width=self.ancho, height=self.alto, format="rgba")
                yield t, np.ascontiguousarray(arr[::-1]).tobytes()

    def _fotogramas_ffmpeg(self, inicio=0.0, fin=None):
        n = self.ancho * self.alto * 4
        if self.vivo:
            entrada = ["-fflags", "nobuffer", "-flags", "low_delay", "-f", "v4l2", "-input_format", "mjpeg",
                       "-video_size", "%dx%d" % (CAPTURA_W, CAPTURA_H), "-framerate", "%g" % CAPTURA_FPS,
                       "-i", self.ruta[len(PREFIJO_V4L2):]]
        else:
            entrada = (["-ss", "%.3f" % inicio] if inicio > 0.0 else []) + ["-i", self.ruta]
        limite = ["-t", "%.3f" % max(0.04, fin - inicio)] if fin is not None and not self.vivo else []
        cmd = ["ffmpeg", "-v", "error", "-nostdin"] + entrada + limite + ["-an",
               "-vf", "scale=%d:%d:flags=bilinear,vflip" % (self.ancho, self.alto),
               "-pix_fmt", "rgba", "-f", "rawvideo", "-"]
        self._proc = proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            i = 0
            while not self._cancelado():
                buf = proc.stdout.read(n)
                while buf is not None and 0 < len(buf) < n:     # lectura parcial de la tuberia
                    mas = proc.stdout.read(n - len(buf))
                    if not mas:
                        break
                    buf += mas
                if not buf or len(buf) < n:
                    return
                yield inicio + i / self.fps, buf
                i += 1
        finally:
            try:
                proc.kill()
            except Exception:
                pass
            try:
                proc.stdout.close()
                proc.wait(timeout=2)
            except Exception:
                pass
            self._proc = None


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
    """Un video listo para usar como textura: decodificador + textura GL RGBA8 propia que se
    actualiza (glTexSubImage2D) solo cuando llega un fotograma nuevo.

    Reloj: arranca con la primera llamada a actualizar() y avanza con `ahora`; si el
    decodificador se queda sin fotogramas el reloj espera (ver docstring del modulo)."""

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
            raise FileNotFoundError("el video %r no existe en assets/" % (self.nombre or "(ninguno)"))
        self.nombre = nombre
        factory = _CaptureLease if str(ruta).startswith(PREFIJO_V4L2) else DecodificadorVideo
        self.dec = factory(ruta, lado, backend)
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
        self._ep = 0                # epoca del decodificador cuyo reloj seguimos
        self._primero = False       # tras un salto: el reloj se alinea con el primer fotograma
        self.pausa = False          # congela el reloj (vhold)
        self.pts = 0.0              # pts del fotograma mostrado
        self.mostrados = 0
        self._motion = None
        self._motion_power = 0.0
        self._motion_t = None
        if getattr(self.dec, "vivo", False):
            from camera_motion import MotionTracker
            self._motion = MotionTracker()

    @property
    def tiempo(self):
        """Posicion en el archivo del fotograma mostrado (segundos)."""
        return self.dec.tiempo_medio(self.pts)

    def actualizar(self, ahora, *, position=None):
        """Sube el fotograma que toca (si hay uno nuevo). True si cambio la textura."""
        gl = self.gl
        if self._t0 is None:
            self._t0 = ahora
            self._ultimo = ahora
        ep = getattr(self.dec, "epoca", 0)
        if ep != self._ep:                                # salto o cambio de region: reloj nuevo
            self._ep, self._primero = ep, True
            self._t0 = self._ultimo = ahora
            self.pts = 0.0
        if self.pausa and not self._primero:
            self._t0 += ahora - self._ultimo              # reloj congelado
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
            pos = float("inf") if getattr(self.dec, "vivo", False) else ahora - self._t0     # en directo: siempre el ultimo
            fr = self.dec.tomar(pos)
        if fr is None:
            if position is None and self.dec.cola_vacia() and not self.dec.terminado:
                self._t0 += ahora - self._ultimo          # el decodificador va por detras: reloj en pausa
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
        """Datos del video. Sin `detalle` solo cambian al cambiar de video: el Renderer publica el
        estado de los decks en cada cambio, y la posicion cambiaria en cada fotograma."""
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
# Fuentes de deck "texture" y "live"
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
    """(modo, (r, g, b), (tolerancia, suavidad, spill, invertir)) de los params key* del deck.
    Sin `key` (o `off`) el deck sale opaco, como siempre."""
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
    """Base de "texture" y "live": una textura a pantalla completa con ajuste cover/contain y,
    si no hay nada que mostrar, el marcador discreto de siempre (el deck nunca queda en negro
    sin explicacion: el motivo esta en estado())."""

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


@decks.register("texture")
class TextureDeck(_DeckPantalla):
    """Una imagen de assets/ (param `image`; si no existe, la primera) a pantalla completa.
    Param `fit`: cover (por defecto) o contain."""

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
                    raise FileNotFoundError("no hay imagenes en assets/")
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
    """Un video de assets/ (param `video`; si no existe, el primero) a pantalla completa, en
    bucle. Sin PyAV ni ffmpeg muestra el marcador y lo dice en estado(). Param `fit`."""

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
        self._region = None          # (a, b) en segundos aplicado al decodificador
        self._vpos = None            # ultimo vpos visto (None: aun no)
        self._vrestart = False
        self._salto = -1e9           # instante del ultimo reposicionar (limite de ritmo)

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
            self._falla("No se encuentra el clip " + clip)
            self._dibujar_marcador(ctx)
            return None
        self._abrir(clip or str(params.get("video") or ""), ctx.ahora, ruta)
        v = self._video
        if v is None:
            self._dibujar_marcador(ctx)
            return None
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

    SALTO_MIN = 0.12                 # s entre reposicionados: un CC rapido no reinicia el decodificador cada fotograma
    REGION_MIN = 0.1                 # s: una region mas corta se ignora (se reproduce el archivo entero)

    def _controlar(self, v, params, ahora):
        """Bucle de region (vin..vout), salto (vpos), reinicio (vrestart) y pausa (vhold)
        sobre el video. Fracciones de la duracion: un CC de MIDI (0..1) las cubre enteras.
        Sin tocar nada el video hace bucle de archivo entero como siempre."""
        dec = v.dec
        v.pausa = bool(params.get("vhold", False))
        dur = dec.duracion
        if getattr(dec, "vivo", False) or not dur or not hasattr(dec, "reposicionar"):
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
        if self._vpos is None:                       # primera lectura: solo se recuerda
            self._vpos = vpos
        origen = None
        if restart and not self._vrestart:
            origen = region[0] if region else 0.0
        elif vpos != self._vpos:
            origen = vpos * dur
        elif region != self._region:
            if region is None:
                origen = v.tiempo                    # sin region: sigue desde donde estaba
            else:
                t = v.tiempo
                origen = t if region[0] <= t < region[1] else region[0]
        if origen is None:
            self._vrestart = restart
            return
        if ahora - self._salto < self.SALTO_MIN:
            return                                   # se aplica en un fotograma posterior
        self._salto = ahora
        self._vpos, self._vrestart, self._region = vpos, restart, region
        dec.reposicionar(origen, region)

    def estado(self):
        info = self._video.estado() if self._video else {}
        if self._aviso:
            info["aviso"] = self._aviso
        if self._error and not info.get("error"):
            info["error"] = self._error
        return info


# ---------------------------------------------------------------------------
# Canales de un shader Shadertoy: preambulo y plan de pasadas
# ---------------------------------------------------------------------------

_MARCA_PREAMBULO = "uniform bool blackout;\n"


def preambulo_canales(tipos):
    """Preambulo Shadertoy de decks.py + iChannel0..3 (tipos: 4 de "sampler2D"|"samplerCube"),
    iChannelResolution/Time, iTimeDelta e iDate. Sampler en highp: en GLES 3 el defecto es lowp."""
    base = decks._PREAMBULO_SHADERTOY
    if _MARCA_PREAMBULO not in base:
        raise RuntimeError("el preambulo Shadertoy de decks.py cambio: actualiza decks_texture")
    extra = ("precision highp sampler2D;\nprecision highp samplerCube;\n"
             "uniform float iTimeDelta;\nuniform vec4 iDate;\n"
             + "".join("uniform %s iChannel%d;\n" % (t, i) for i, t in enumerate(tipos))
             + "uniform vec3 iChannelResolution[4];\nuniform float iChannelTime[4];\n")
    return base.replace(_MARCA_PREAMBULO, _MARCA_PREAMBULO + extra, 1)


class _Pasada:
    def __init__(self, nombre, codigo, canales):
        self.nombre = nombre
        self.codigo = codigo
        self.canales = canales            # {0..3: spec declarado}
        self.tipos = ["samplerCube" if canales.get(i, {}).get("tipo") == "cubo" else "sampler2D"
                      for i in range(4)]
        self.prog = None
        self.locs = {}


class _Buffer:
    """Dos texturas con FBO (ping-pong): `cur` es el ultimo fotograma completo; cada fotograma
    se escribe en 1 - cur y luego cur pasa a ser ese."""

    def __init__(self):
        self.tex = [None, None]
        self.fbo = [None, None]
        self.cur = 0


class Plan:
    """Pasadas (buffers A..D + imagen) de un shader con canales. decks.Neon lo usa con tres
    llamadas: pasadas(ctx, neon) antes de la pasada final, enlazar(ctx, loc) justo antes de
    dibujarla y desenlazar() despues; liberar() al soltarlo."""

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
        self._video_fallos = {}           # nombre -> instante del fallo
        self._muestreos = {}              # (objetivo, tex) -> (filtro, borde) ya aplicado
        self._enlazados = []

    # --- compilacion ---
    def compilar(self):
        """Compila los programas de todas las pasadas. Los de buffer quedan en el plan; el de la
        pasada final se devuelve (lo posee y borra decks.Neon). Si algo falla no deja basura."""
        gl = self.gl
        creados = []
        try:
            for nombre in self.orden:
                p = self.pasada[nombre]
                fs = preambulo_canales(p.tipos) + p.codigo + "\n"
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
                    self._avisar("buffers en RGBA8: el contexto no renderiza en medio flotante")
                return
            except Exception as e:
                ultimo = e
                self._liberar_buffers()
        raise RuntimeError("no se pudieron crear los buffers: %s" % ultimo)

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

    # --- resolucion de canales ---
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
                        self._avisar("ch%d no puede sustituir un cubo: se mantiene lo declarado" % i)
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
            self._avisar("video: %s (el canal queda negro)" % e)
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
                self._avisar("el buffer %s no existe en este shader" % spec["nombre"])
                return neutro
            return (t2d, b.tex[b.cur], self.ancho, self.alto, 0.0,
                    ("lineal" if spec["filtro"] == "mipmap" else spec["filtro"], spec["borde"]))
        if tipo == "video":
            v = self._video(spec["nombre"])
            if v is None:
                return neutro
            return (t2d, v.tex, v.ancho, v.alto, v.tiempo,
                    ("lineal" if spec["filtro"] == "mipmap" else spec["filtro"], spec["borde"]))
        return neutro

    def _actualizar_videos(self, ctx):
        """Sube el fotograma que toca de cada video en uso y cierra los que ya no se usan."""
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

    # --- uniformes y enlace de una pasada ---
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

    # --- interfaz con decks.Neon ---
    def pasadas(self, ctx, neon):
        """Ejecuta los buffers A..D (en orden) y deja listo el fotograma de la pasada final."""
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
        """Texturas y uniformes de canales de la pasada final (con su programa ya en uso)."""
        self._enlazar_pasada(self.pasada["imagen"], loc, ctx, True)

    def desenlazar(self):
        """Suelta las unidades de textura usadas (el resto del renderer no espera nada enlazado)."""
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
    """Gancho de decks.Neon (decks.FABRICA_CANALES): None si el shader no usa canales ni
    directivas (camino de siempre); si no, (plan, programa de la pasada final). Lanza
    RuntimeError si la declaracion es invalida o no compila (Neon conserva el shader anterior)."""
    try:
        decl = catalog.analizar_fuente(fuente)
        if not (decl["dirigido"] or decl["usa_canales"]):
            return None
    except Exception as e:                       # nunca estropear un shader que no usa canales
        decks._log("canales: no se pudo analizar %s (%s); se compila como siempre" % (ident, e))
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
