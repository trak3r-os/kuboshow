"""3D object layer of Shader Desk: "object" deck source and the reusable Scene3D class.

What it does
    Draws an OBJ model (from assets/models/) with perspective camera, a directional light plus
    ambient and a selectable material, over TRANSPARENT BLACK BACKGROUND (rgba = 0,0,0,0): thus the
    A/B mixer composes it over a shader (the compositor of decks.py only reads rgb, so the color
    comes premultiplied: what is not object contributes 0; with blend "add" or "screen" the
    object is added to the shader, with "normal" to mix .5 it darkens it by half).
    The FBO deck of decks.py does not have depth: the scene creates its own destination (RGBA8 texture +
    16-bit depth renderbuffer, with 4x MSAA if the driver supports it) and the source
    returns that texture (decks.py supports render() returning a texture id).

"object" source (registered when importing this module; decks.py imports it at the end)
    Objeto3D()                    source class: init(gl, w, h) / render(ctx) -> texture id /
                                  release() / state() -> {"model", "material", "triangles",
                                  "samples"[, "error"]}.
    Store parameters it reads (all linkable to MIDI/audio/OSC like any other):
      model   enum  one of the OBJ in assets/models (beveled_cube, icosphere, prism, supershape,
                    terrain, torus, trefoil_knot). Validated against the folder: an unknown one
                    is ignored, noted in state()["error"] and continued with the previous one.
      material enum weave | copper | cyan (PPM textures) | hologram | chrome (procedural).
      rotX/rotY/rotZ  degrees. ADDED to the automatic rotation: rotY_efectivo = rotY + giro_auto.
      spin    -2..2 automatic rotation over Y; 1 = 36 degrees/s (one turn every 10 s). Integrated
              with ctx.ahora (real clock, does not depend on the global speed) and bounds the dt jump.
      scale   scale (0.2..3, effective bounded to 3.5 to not cross the camera's near plane).
      pulse   0..1 scale hit (+30 %) and edge brightness; with instantaneous attack and exponential decay
              (~0.15 s), designed for audio.beat.
      posX/posY -1..1  the center of the object goes from edge to edge of the screen.
      light     -180..180 azimuth of the directional light (degrees around Y).
      hue, level  the globals: hue affects hologram/chrome (weave/copper/cyan
                  preserve their texture color), level modulates the light intensity.

Scene3D: reusable 3D layer, WITHOUT UI dependencies (it will be used by the extruded 3D text
(2.3 bis) and the event triggers). Only needs an active GL context with the PyOpenGL signature
used by decks.py. Public API:
    esc = Scene3D(gl, width, height, samples=None)   creates destination and GL resources (samples: 0/1 without
                                                     MSAA, None = variable SHADERDESK_MSAA or 4)
    esc.camara    Camera: .eye .target .up (tuples), .fov (degrees), .near, .far,
                  .matriz_vista(), .matriz_proyeccion(aspect). By default eye (0,0,4) looking
                  at the origin, fov 40, near .25, far 16.
    esc.luz       Light: .azimuth, .elevation (degrees), .color (rgb), .intensity, .ambient;
                  .direction() -> unit vector towards the light.
    esc.malla_obj(key, path)         OBJ MeshGL, with LRU cache (max. 4 meshes and 120 000
                                       triangles); the cache releases the ones it expels.
    esc.subir_malla(data)             MeshGL from own MeshData (extruded text...);
                                       who uploads it must call malla.liberar().
    esc.comenzar(time=0.0)           binds the destination, clears color (0,0,0,0) and depth.
    esc.dibujar_malla(mesh, model, material="weave", tint=None, pulse=0.0)
                                       ONE glDrawElements per object. `modelo` is a 4x4 matrix
                                       (list of 16, columns) e.g. Escena3D.matriz_modelo(...).
    esc.terminar() -> texture id    resolves MSAA, restores FBO/viewport/VAO and GL state;
                                       the texture is of the scene (valid until the next
                                       begin), not copied nor read to the CPU.
    esc.liberar()                      releases everything (destination, programs, textures, cache).
    Escena3D.matriz_modelo(pos, rot_grados, scale, pose=None)   T * Rz * Rx * Ry * S * pose.
    esc.posicion_pantalla(x, y)        x,y in -1..1 of screen -> world position in the z=0 plane.
  Own meshes: MeshData(positions, normals, uvs, indices) with flat lists (xyz, xyz, uv,
  triangles of 3 indices). analizar_obj(text) / cargar_obj(path) read OBJ (v, vn, vt, f with
  triangles and fan polygons, negative indices; smooth normals if missing).

Performance (Raspberry Pi 4, 1 GB, 640x360 at 25 fps): one draw call per object, 16-bit indices if they fit
(if not, 32), interleaved VBO of 32 bytes per vertex, no GPU->CPU read and
no texture copies. HARD parser limit: 50 000 triangles and 8 MB per OBJ (clear error).
Recommended <= 20 000 triangles per scene (estimation WITHOUT MEASURING on the Pi: the vertex phase of
V3D moves the order of 1 triangle per clock cycle with plenty to spare, but there is no Pi to confirm it).
The included models have from 24 to 4 800. Changing the model analyzes the OBJ synchronously
(50-90 ms on the PC for the 4 800-triangle ones; on the Pi 4 it will be several times more, WITHOUT MEASURING),
so it is advisable to do it with the hidden deck; once in cache the change is free. The
GLSL program of each material family is compiled the first time it is used (hologram and chrome cost
a small hitch the first time they are chosen). No culling (open meshes like terrain, text with
doubtful orientation): the normals are flipped towards the camera in the fragment.
MSAA 4x: SHADERDESK_MSAA=0 disables it (cost on the Pi unmeasured; if the driver does not support it it
falls back to no MSAA).
"""
import array
import collections
import ctypes
import math
import os
import re
import sys

import brand_assets
import decks
from decks import DeckSource, compilar_programa, _borrar, _entero, _log, register

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA_ASSETS = os.path.join(AQUI, "assets")
CARPETA_MODELOS = os.path.join(CARPETA_ASSETS, "models")

MAX_TRIANGULOS = 50000                  # hard limit by OBJ
MAX_BYTES_OBJ = 8 * 1024 * 1024
CACHE_MAX_MALLAS = 4                    # meshes resident at the same time
CACHE_MAX_TRIANGULOS = 120000           # sum of resident triangles
ESCALA_MAX = 3.5                        # maximum effective scale (the camera is at 4, near = .25)
GRADOS_POR_SPIN = 36.0                  # degrees/s with spin = 1
PULSO_AMPLITUD = 0.30                   # +30 % scale with pulse = 1
PULSO_CAIDA = 6.5                       # 1/s: exp(-6.5 t) = 0.15 s time constant
DT_MAX = 0.25                           # dt limit of the automatic spin (pauses, blocks)

_RE_NOMBRE = re.compile(r"^[A-Za-z0-9_\-]{1,48}$")

# ---------------------------------------------------------------------------
# 4x4 algebra (lists of 16 floats, column order as expected by OpenGL)
# ---------------------------------------------------------------------------


def mat_identidad():
    return [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def mat_mul(a, b):
    """a * b (b is applied first)."""
    r = [0.0] * 16
    for c in range(4):
        for f in range(4):
            r[c * 4 + f] = (a[f] * b[c * 4] + a[4 + f] * b[c * 4 + 1]
                            + a[8 + f] * b[c * 4 + 2] + a[12 + f] * b[c * 4 + 3])
    return r


def mat_traslacion(x, y, z):
    m = mat_identidad()
    m[12], m[13], m[14] = x, y, z
    return m


def mat_escala(sx, sy=None, sz=None):
    sy = sx if sy is None else sy
    sz = sx if sz is None else sz
    m = mat_identidad()
    m[0], m[5], m[10] = sx, sy, sz
    return m


def mat_rot_x(grados):
    c, s = math.cos(math.radians(grados)), math.sin(math.radians(grados))
    return [1.0, 0.0, 0.0, 0.0, 0.0, c, s, 0.0, 0.0, -s, c, 0.0, 0.0, 0.0, 0.0, 1.0]


def mat_rot_y(grados):
    c, s = math.cos(math.radians(grados)), math.sin(math.radians(grados))
    return [c, 0.0, -s, 0.0, 0.0, 1.0, 0.0, 0.0, s, 0.0, c, 0.0, 0.0, 0.0, 0.0, 1.0]


def mat_rot_z(grados):
    c, s = math.cos(math.radians(grados)), math.sin(math.radians(grados))
    return [c, s, 0.0, 0.0, -s, c, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def mat_perspectiva(fov_grados, aspecto, cerca, lejos):
    f = 1.0 / math.tan(math.radians(fov_grados) * 0.5)
    d = cerca - lejos
    return [f / aspecto, 0.0, 0.0, 0.0,
            0.0, f, 0.0, 0.0,
            0.0, 0.0, (lejos + cerca) / d, -1.0,
            0.0, 0.0, 2.0 * lejos * cerca / d, 0.0]


def _norm3(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / n, v[1] / n, v[2] / n) if n > 1e-12 else (0.0, 1.0, 0.0)


def _cruz3(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _punto3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def mat_mirar(ojo, objetivo, arriba):
    f = _norm3((objetivo[0] - ojo[0], objetivo[1] - ojo[1], objetivo[2] - ojo[2]))
    s = _norm3(_cruz3(f, arriba))
    u = _cruz3(s, f)
    return [s[0], u[0], -f[0], 0.0,
            s[1], u[1], -f[1], 0.0,
            s[2], u[2], -f[2], 0.0,
            -_punto3(s, ojo), -_punto3(u, ojo), _punto3(f, ojo), 1.0]


def mat_normal(m):
    """Normal matrix (inverse transpose of the upper 3x3) as 9 floats per column."""
    a, b, c = m[0], m[4], m[8]          # fila 0
    d, e, f = m[1], m[5], m[9]          # fila 1
    g, h, i = m[2], m[6], m[10]         # fila 2
    cof = [e * i - f * h, f * g - d * i, d * h - e * g,
           c * h - b * i, a * i - c * g, b * g - a * h,
           b * f - c * e, c * d - a * f, a * e - b * d]       # cofactors by rows
    det = a * cof[0] + b * cof[1] + c * cof[2]
    if abs(det) < 1e-12:
        return [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
    k = 1.0 / det
    # the inverse transpose is cof/det; GL expects columns: column j = row j of cof
    return [x * k for x in cof]


def mat_punto(m, p):
    return (m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
            m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
            m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14])


def hsv_a_rgb(h, s=1.0, v=1.0):
    h = (h % 1.0) * 6.0
    i = int(h)
    f = h - i
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i % 6]


# ---------------------------------------------------------------------------
# Mesh in CPU and OBJ reader
# ---------------------------------------------------------------------------


_CONSTANTES_EXTRA = {"GL_LINES": 1, "GL_POLYGON_OFFSET_FILL": 0x8037}


def _cte(gl, nombre):
    """GL constant; some development shims don't bring the wire ones, the standard values are used."""
    return getattr(gl, nombre, _CONSTANTES_EXTRA[nombre])


class DatosMalla:
    """Mesh in CPU: vertices with position, normal and uv, and triangles of 3 indices.

    positions/normals: flat xyz lists; uvs: flat uv list; indices: flat list (3 per
    triangle). Lists, tuples or array.array are accepted."""

    def __init__(self, posiciones, normales, uvs, indices, nombre="malla"):
        self.nombre = nombre
        self.posiciones = array.array("f", posiciones)
        self.normales = array.array("f", normales)
        self.uvs = array.array("f", uvs)
        self.indices = array.array("I", indices)
        self.validar()

    @property
    def n_vertices(self):
        return len(self.posiciones) // 3

    @property
    def triangulos(self):
        return len(self.indices) // 3

    def validar(self):
        n = len(self.posiciones) // 3
        if len(self.posiciones) % 3 or len(self.normales) != 3 * n or len(self.uvs) != 2 * n:
            raise ValueError("%s: inconsistent sizes of positions/normals/uvs" % self.nombre)
        if n == 0 or not self.indices or len(self.indices) % 3:
            raise ValueError("%s: no triangles" % self.nombre)
        if max(self.indices) >= n:
            raise ValueError("%s: index out of range" % self.nombre)
        if self.triangulos > MAX_TRIANGULOS:
            raise ValueError("%s: %d triangulos (maximo %d)" % (self.nombre, self.triangulos, MAX_TRIANGULOS))

    def tipo_indice(self):
        """'H' (16 bits) if all vertices fit, 'I' (32 bits) if not."""
        return "H" if self.n_vertices <= 65535 else "I"

    def entrelazado(self):
        """array('f') with position(3) + normal(3) + uv(2) per vertex (32 bytes)."""
        n = self.n_vertices
        out = array.array("f", bytes(32 * n))
        out[0::8] = self.posiciones[0::3]
        out[1::8] = self.posiciones[1::3]
        out[2::8] = self.posiciones[2::3]
        out[3::8] = self.normales[0::3]
        out[4::8] = self.normales[1::3]
        out[5::8] = self.normales[2::3]
        out[6::8] = self.uvs[0::2]
        out[7::8] = self.uvs[1::2]
        return out

    def indices_gl(self):
        return array.array(self.tipo_indice(), self.indices)


def _indice_obj(txt, cuantos, linea):
    """OBJ index (base 1, or negative relative to the end) to base 0; '' -> None."""
    if txt == "":
        return None
    try:
        i = int(txt)
    except ValueError:
        raise ValueError("line %d: non-numeric index %r" % (linea, txt))
    if i > 0:
        i -= 1
    elif i < 0:
        i += cuantos
    else:
        raise ValueError("line %d: invalid index 0" % linea)
    if not 0 <= i < cuantos:
        raise ValueError("line %d: index %s out of range (there are %d)" % (linea, txt, cuantos))
    return i


def _flotante(txt, linea):
    try:
        v = float(txt)
    except ValueError:
        raise ValueError("line %d: invalid number %r" % (linea, txt))
    if not math.isfinite(v):
        raise ValueError("line %d: non-finite value" % linea)
    return v


def analizar_obj(texto, normalizar=True, max_triangulos=MAX_TRIANGULOS, nombre="obj"):
    """Converts an OBJ to MeshData.

    Understands v, vn, vt, and f (triangles and polygons, these as fans from the first vertex, which is exact for convex polygons); ignores the rest (o, g, s, usemtl...). Supports negative indices and the forms v, v/vt, v//vn, and v/vt/vn. Lack of vn: smooth normals by position (weighted average by area). Lack of vt: planar uv over XY. `normalizar` centers the model and scales it to a unit sphere for scale=1 to occupy the same space regardless of the model's size. Raises ValueError with the problematic line or if there are more than `max_triangulos` triangles."""
    pos, nor, tex = [], [], []
    mapa = {}                          # (v, vt, vn) -> output vertex index
    mapa_texto = {}                    # "v/vt/vn" (only positive indices) -> (v, vt, vn) already resolved
    salida = []                        # (iv, it, inn) per output vertex
    tris = []
    for numero, linea in enumerate(texto.splitlines(), 1):
        if "#" in linea:
            linea = linea.split("#", 1)[0]
        partes = linea.split()
        if not partes:
            continue
        clave = partes[0]
        if clave == "v":
            if len(partes) < 4:
                raise ValueError("line %d: v needs x, y, and z" % numero)
            pos.append((_flotante(partes[1], numero), _flotante(partes[2], numero),
                        _flotante(partes[3], numero)))
        elif clave == "vn":
            if len(partes) < 4:
                raise ValueError("line %d: vn needs x, y, and z" % numero)
            nor.append((_flotante(partes[1], numero), _flotante(partes[2], numero),
                        _flotante(partes[3], numero)))
        elif clave == "vt":
            if len(partes) < 3:
                raise ValueError("line %d: vt needs u v" % numero)
            tex.append((_flotante(partes[1], numero), _flotante(partes[2], numero)))
        elif clave == "f":
            if len(partes) < 4:
                raise ValueError("line %d: a face needs at least 3 vertices" % numero)
            ids = []
            for p in partes[1:]:
                k = mapa_texto.get(p)
                if k is None:
                    # Slow and complete path (negatives, v shapes, v/vt, v//vn, errors). Its
                    # result is stored as text: OBJ repeats each "v/vt/vn" in several
                    # faces and thus the cost of parsing each vertex is paid only once.
                    trozos = p.split("/")
                    if len(trozos) > 3:
                        raise ValueError("line %d: invalid face vertex %r" % (numero, p))
                    trozos += [""] * (3 - len(trozos))
                    iv = _indice_obj(trozos[0], len(pos), numero)
                    if iv is None:
                        raise ValueError("line %d: face without vertex index" % numero)
                    k = (iv, _indice_obj(trozos[1], len(tex), numero),
                         _indice_obj(trozos[2], len(nor), numero))
                    # A negative index depends on how many data there are now: it is not memorized.
                    if "-" not in p:
                        mapa_texto[p] = k
                idx = mapa.get(k)
                if idx is None:
                    idx = mapa[k] = len(salida)
                    salida.append(k)
                ids.append(idx)
            for j in range(1, len(ids) - 1):
                tris.append((ids[0], ids[j], ids[j + 1]))
            if len(tris) > max_triangulos:
                raise ValueError("%s: more than %d triangles (limit of the object layer)"
                                 % (nombre, max_triangulos))
    if not tris:
        raise ValueError("%s: the OBJ has no faces" % nombre)

    # Smooth normals for vertices without vn: accumulation by position index.
    acum = {}
    if any(k[2] is None for k in salida):
        for a, b, c in tris:
            va, vb, vc = salida[a][0], salida[b][0], salida[c][0]
            pa, pb, pc = pos[va], pos[vb], pos[vc]
            n = _cruz3((pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]),
                       (pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]))
            for v in (va, vb, vc):
                t = acum.get(v)
                acum[v] = n if t is None else (t[0] + n[0], t[1] + n[1], t[2] + n[2])

    p_out = [pos[k[0]] for k in salida]
    centro, escala = (0.0, 0.0, 0.0), 1.0
    if normalizar:
        mn = [min(p[i] for p in p_out) for i in range(3)]
        mx = [max(p[i] for p in p_out) for i in range(3)]
        centro = [(mn[i] + mx[i]) * 0.5 for i in range(3)]
        radio = max(math.sqrt(sum((p[i] - centro[i]) ** 2 for i in range(3))) for p in p_out)
        if radio < 1e-9:
            raise ValueError("%s: degenerate model (no volume)" % nombre)
        escala = 1.0 / radio
    posiciones, normales, uvs = [], [], []
    for (iv, it, inn), p in zip(salida, p_out):
        x, y, z = ((p[0] - centro[0]) * escala, (p[1] - centro[1]) * escala, (p[2] - centro[2]) * escala)
        posiciones += (x, y, z)
        if inn is not None:
            normales += _norm3(nor[inn])
        else:
            normales += _norm3(acum.get(iv, (0.0, 1.0, 0.0)))
        if it is not None:
            uvs += tex[it]
        else:
            uvs += (x * 0.5 + 0.5, y * 0.5 + 0.5)
    indices = [i for t in tris for i in t]
    return DatosMalla(posiciones, normales, uvs, indices, nombre)


def cargar_obj(ruta, normalizar=True, max_triangulos=MAX_TRIANGULOS):
    """Reads an OBJ from the disk (rejects files larger than MAX_BYTES_OBJ)."""
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    if os.path.getsize(ruta) > MAX_BYTES_OBJ:
        raise ValueError("%s: fichero demasiado grande (maximo %d bytes)" % (nombre, MAX_BYTES_OBJ))
    with open(ruta, "r", encoding="utf-8", errors="replace") as f:
        return analizar_obj(f.read(), normalizar, max_triangulos, nombre)


def modelos_disponibles(carpeta=None):
    """Names (without .obj) of the models in assets/models, sorted."""
    carpeta = CARPETA_MODELOS if carpeta is None else carpeta
    try:
        nombres = [f[:-4] for f in os.listdir(carpeta) if f.lower().endswith(".obj")]
    except OSError:
        return []
    return sorted(n for n in nombres if _RE_NOMBRE.match(n))


def ruta_modelo(nombre, carpeta=None):
    """Path of a validated model against the folder (no separators or '..'); None if it does not exist.
    Uploaded logos (logo_*) come from the brand directory."""
    if carpeta is None and brand_assets.is_id("logos", nombre):
        return brand_assets.logo_obj(nombre)
    if not isinstance(nombre, str) or not _RE_NOMBRE.match(nombre):
        return None
    ruta = os.path.join(CARPETA_MODELOS if carpeta is None else carpeta, nombre + ".obj")
    return ruta if os.path.isfile(ruta) else None


# ---------------------------------------------------------------------------
# Mesh cache (independent of GL: only needs .triangles and .release())
# ---------------------------------------------------------------------------


class CacheMallas:
    """LRU with a limit of meshes and total triangles; releases the ones it expels.

    `obtener(clave, fabrica)` returns the cached mesh or creates it with `fabrica()` (which can
    throw: the error propagates and nothing is saved). Never expels the newly created one."""

    def __init__(self, max_mallas=CACHE_MAX_MALLAS, max_triangulos=CACHE_MAX_TRIANGULOS):
        self.max_mallas = max(1, int(max_mallas))
        self.max_triangulos = max(1, int(max_triangulos))
        self._mallas = collections.OrderedDict()

    def __len__(self):
        return len(self._mallas)

    def __contains__(self, clave):
        return clave in self._mallas

    def claves(self):
        return list(self._mallas)

    @property
    def triangulos(self):
        return sum(m.triangulos for m in self._mallas.values())

    def obtener(self, clave, fabrica):
        malla = self._mallas.get(clave)
        if malla is not None:
            self._mallas.move_to_end(clave)
            return malla
        malla = fabrica()
        self._mallas[clave] = malla
        while len(self._mallas) > 1 and (len(self._mallas) > self.max_mallas
                                         or self.triangulos > self.max_triangulos):
            vieja = next(iter(self._mallas))
            self._soltar(self._mallas.pop(vieja))
        return malla

    def soltar(self, clave):
        malla = self._mallas.pop(clave, None)
        if malla is not None:
            self._soltar(malla)

    def vaciar(self):
        while self._mallas:
            self._soltar(self._mallas.popitem()[1])

    @staticmethod
    def _soltar(malla):
        try:
            malla.liberar()
        except Exception as e:
            _log("object: error releasing a mesh: %s" % e)


# ---------------------------------------------------------------------------
# PPM textures and materials
# ---------------------------------------------------------------------------


def leer_ppm(ruta):
    """PPM P3 (text) or P6 (binary) of 8 bits -> (width, height, RGB bytes)."""
    with open(ruta, "rb") as f:
        datos = f.read()
    pos = 0
    cabecera = []

    def siguiente():
        nonlocal pos
        while pos < len(datos):
            if datos[pos:pos + 1] == b"#":
                while pos < len(datos) and datos[pos:pos + 1] not in (b"\n", b"\r"):
                    pos += 1
            elif datos[pos:pos + 1].isspace():
                pos += 1
            else:
                break
        ini = pos
        while pos < len(datos) and not datos[pos:pos + 1].isspace():
            pos += 1
        return datos[ini:pos]

    magia = siguiente()
    if magia not in (b"P3", b"P6"):
        raise ValueError("%s: not a PPM P3/P6" % os.path.basename(ruta))
    for _ in range(3):
        cabecera.append(int(siguiente()))
    ancho, alto, maximo = cabecera
    if ancho < 1 or alto < 1 or ancho > 4096 or alto > 4096 or not 0 < maximo < 256:
        raise ValueError("%s: dimensiones o maximo no admitidos" % os.path.basename(ruta))
    n = ancho * alto * 3
    if magia == b"P6":
        pos += 1                                       # a single space after maxval
        pix = datos[pos:pos + n]
    else:
        pix = bytes(int(siguiente()) for _ in range(n))
    if len(pix) != n:
        raise ValueError("%s: datos incompletos" % os.path.basename(ruta))
    if maximo != 255:
        pix = bytes(min(255, v * 255 // maximo) for v in pix)
    return ancho, alto, pix


# family: GLSL program (tex / holo / cromo). For "tex": PPM texture, uv repetition, filter
# (nearest | mip) and light response (specular, shine, metal = how much has the specular
# texture) and Fresnel edge (rim, rim_fuerza).
MATERIALES = {
    "weave": dict(familia="tex", textura="weave.ppm", uv=4.0, filtro="nearest",
                  especular=0.18, brillo=18.0, metal=0.0, rim=(1.0, 0.78, 0.35), rim_fuerza=0.45),
    "cobre": dict(familia="tex", textura="cobre.ppm", uv=2.0, filtro="mip",
                  especular=0.95, brillo=44.0, metal=0.85, rim=(1.0, 0.62, 0.38), rim_fuerza=0.55),
    "cian": dict(familia="tex", textura="cian.ppm", uv=2.0, filtro="mip",
                 especular=0.55, brillo=30.0, metal=0.35, rim=(0.40, 0.95, 1.0), rim_fuerza=0.85),
    "holograma": dict(familia="holo", rim_fuerza=1.25),
    "cromo": dict(familia="cromo", rim_fuerza=1.0),
    "esmalte": dict(familia="esmalte", rim_fuerza=0.6),
    "obsidiana": dict(familia="obsidiana", rim_fuerza=0.85),
    # wireframe: only the edges, in neon; "wireframe" hides the backs (hidden line), "rayosx" leaves them visible
    "alambre": dict(familia="alambre", rim_fuerza=1.0, transparente=False),
    "rayosx": dict(familia="alambre", rim_fuerza=1.0, transparente=True),
    # CC0 photos from Poly Haven (see assets/TEXTURAS-CC0.txt), cropped to 256x256
    "metal_azul": dict(familia="tex", textura="metal_azul.ppm", uv=1.5, filtro="mip",
                       especular=0.9, brillo=48.0, metal=0.8, rim=(0.45, 0.7, 1.0), rim_fuerza=0.6),
    "metal_oxidado": dict(familia="tex", textura="metal_oxidado.ppm", uv=1.5, filtro="mip",
                          especular=0.35, brillo=14.0, metal=0.4, rim=(1.0, 0.6, 0.3), rim_fuerza=0.4),
    "terrazo": dict(familia="tex", textura="terrazo.ppm", uv=2.0, filtro="mip",
                    especular=0.5, brillo=26.0, metal=0.0, rim=(1.0, 0.95, 0.9), rim_fuerza=0.35),
    "terciopelo": dict(familia="tex", textura="terciopelo.ppm", uv=2.0, filtro="mip",
                       especular=0.08, brillo=6.0, metal=0.0, rim=(1.0, 0.55, 0.75), rim_fuerza=1.0),
    "placa": dict(familia="tex", textura="placa.ppm", uv=1.5, filtro="mip",
                  especular=0.85, brillo=40.0, metal=0.9, rim=(0.8, 0.9, 1.0), rim_fuerza=0.5),
    "cuadros": dict(familia="tex", textura="cuadros.ppm", uv=2.0, filtro="mip",
                    especular=0.4, brillo=22.0, metal=0.0, rim=(1.0, 1.0, 1.0), rim_fuerza=0.4),
    "losa": dict(familia="tex", textura="losa.ppm", uv=2.0, filtro="mip",
                 especular=0.3, brillo=16.0, metal=0.0, rim=(0.9, 0.95, 1.0), rim_fuerza=0.4),
}
MATERIAL_POR_DEFECTO = "weave"

# ---------------------------------------------------------------------------
# GLSL
# ---------------------------------------------------------------------------

VS_OBJETO = """#version 300 es
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNor;
layout(location = 2) in vec2 aUv;
uniform mat4 uMVP;
uniform mat4 uModelo;
uniform mat3 uNormal;
out vec3 vPos;
out vec3 vNor;
out vec2 vUv;
void main() {
    vPos = (uModelo * vec4(aPos, 1.0)).xyz;
    vNor = uNormal * aNor;
    vUv = aUv;
    gl_Position = uMVP * vec4(aPos, 1.0);
}
"""

_FS_CABECERA = """#version 300 es
precision highp float;
in vec3 vPos;
in vec3 vNor;
in vec2 vUv;
uniform vec3 uCam;
uniform vec3 uLuz;
uniform vec3 uColorLuz;
uniform vec3 uAmbiente;
uniform vec3 uTinte;
uniform float uTiempo;
uniform float uRimFuerza;
out vec4 fragColor;
"""

# Diffuse (Lambert + ambient) + specular Blinn-Phong + Fresnel edge over a texture.
FS_TEX = _FS_CABECERA + """
uniform sampler2D uTex;
uniform float uUvEscala;
uniform float uEspecular;
uniform float uBrillo;
uniform float uMetal;
uniform vec3 uRim;
void main() {
    vec3 N = normalize(vNor);
    vec3 V = normalize(uCam - vPos);
    if (dot(N, V) < 0.0) N = -N;
    vec3 L = normalize(uLuz);
    vec3 base = texture(uTex, vUv * uUvEscala).rgb * uTinte;
    float nl = max(dot(N, L), 0.0);
    vec3 H = normalize(L + V);
    float espec = pow(max(dot(N, H), 0.0), uBrillo) * uEspecular * step(0.0001, nl);
    vec3 colEsp = mix(vec3(1.0), base, uMetal);
    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.0);
    vec3 col = base * (uAmbiente + uColorLuz * nl) + uColorLuz * colEsp * espec
             + uRim * fresnel * uRimFuerza;
    fragColor = vec4(col, 1.0);
}
"""

# Hologram: emissive, tinted by uTint, with sweeping lines that rise and a bright edge.
FS_HOLO = _FS_CABECERA + """
void main() {
    vec3 N = normalize(vNor);
    vec3 V = normalize(uCam - vPos);
    if (dot(N, V) < 0.0) N = -N;
    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 2.0);
    float lineas = smoothstep(0.25, 0.75, 0.5 + 0.5 * sin(vPos.y * 38.0 - uTiempo * 2.5));
    float parpadeo = 0.93 + 0.07 * sin(uTiempo * 31.0);
    float nl = max(dot(N, normalize(uLuz)), 0.0);
    vec3 col = uTinte * (0.12 + 0.60 * fresnel * uRimFuerza + 0.25 * nl * (uColorLuz.r + 0.0))
             * (0.45 + 0.55 * lineas) * parpadeo;
    col += vec3(pow(fresnel, 6.0) * 0.35);
    fragColor = vec4(col, 1.0);
}
"""

# Chrome: reflection of a procedural study environment (sky, ground, horizon band, boxes of
# light and a flash in the direction of the light) with a touch of tint and Fresnel edge.
FS_CROMO = _FS_CABECERA + """
void main() {
    vec3 N = normalize(vNor);
    vec3 V = normalize(uCam - vPos);
    if (dot(N, V) < 0.0) N = -N;
    vec3 R = reflect(-V, N);
    float h = R.y;
    vec3 cielo = mix(vec3(0.10, 0.13, 0.20), vec3(0.62, 0.76, 1.00), smoothstep(-0.05, 0.95, h));
    vec3 suelo = mix(vec3(0.16, 0.11, 0.08), vec3(0.015, 0.015, 0.025), smoothstep(0.0, -0.85, h));
    vec3 env = mix(suelo, cielo, smoothstep(-0.04, 0.04, h));
    env += vec3(1.0, 0.96, 0.88) * smoothstep(0.14, 0.0, abs(h)) * 0.85;
    float caja = smoothstep(0.80, 0.90, sin(R.x * 2.6 + 0.8)) * smoothstep(0.05, 0.45, h)
               * smoothstep(0.95, 0.55, h);
    env += vec3(1.0) * caja * 1.1;
    float sol = pow(max(dot(R, normalize(uLuz)), 0.0), 60.0) * 2.2;
    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 4.0);
    vec3 col = env * mix(vec3(1.0), uTinte, 0.55) * (0.80 + 0.20 * uColorLuz.r)
             + uColorLuz * sol + uTinte * fresnel * uRimFuerza * 0.5;
    fragColor = vec4(col, 1.0);
}
"""

FS_ESMALTE = _FS_CABECERA + """
// Autor: KuboShow Live team
// Licencia: MIT
void main() {
    vec3 N = normalize(vNor);
    vec3 V = normalize(uCam - vPos);
    if (dot(N, V) < 0.0) N = -N;

    // Luz difusa suave
    vec3 L = normalize(uLuz);
    float dif = max(dot(N, L), 0.0);

    // Brillo especular reflejado
    vec3 H = normalize(L + V);
    float esp = pow(max(dot(N, H), 0.0), 64.0);

    // Olas pintadas finas basadas en vUv, sin textura
    float onda = sin(vUv.x * 40.0 + uTiempo * 2.0) * sin(vUv.y * 30.0 - uTiempo * 1.5);
    float ondaSuave = onda * 0.5 + 0.5;

    // Color base esmalte: crema con toque turquesa claro
    vec3 base = mix(vec3(0.95, 0.93, 0.88), vec3(0.75, 0.92, 0.92), ondaSuave * 0.4);

    base *= mix(vec3(1.0), uTinte, 0.2);
    vec3 color = base * (uAmbiente + dif * uColorLuz) + esp * uColorLuz * 0.6;
    fragColor = vec4(color, 1.0);
}
"""

FS_OBSIDIANA = _FS_CABECERA + """
// Autor: KuboShow Live team
// Licencia: MIT
void main() {
    vec3 N = normalize(vNor);
    vec3 V = normalize(uCam - vPos);
    if (dot(N, V) < 0.0) N = -N;

    // Luz difusa tenue para vidrio volcánico
    vec3 L = normalize(uLuz);
    float dif = max(dot(N, L), 0.0);

    // Brillo especular agudo y brillante
    vec3 H = normalize(L + V);
    float esp = pow(max(dot(N, H), 0.0), 128.0);

    // Borde cálido (rim) para legibilidad sobre fondo oscuro
    float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0);
    vec3 colorRim = vec3(1.0, 0.6, 0.3) * rim * uRimFuerza;

    // Color base: violeta oscuro volcánico
    vec3 base = vec3(0.12, 0.05, 0.18);

    base *= mix(vec3(1.0), uTinte, 0.2);
    vec3 color = base * (uAmbiente + dif * uColorLuz * 0.5) + esp * uColorLuz * 0.8 + colorRim;
    fragColor = vec4(color, 1.0);
}
"""

# Wireframe: neon lines (cyan by default, multiplied by the tint) with a rising sweep, more
# brightness in the outline and faded with distance. The fill is not drawn: only the edges.
FS_ALAMBRE = _FS_CABECERA + """
void main() {
    vec3 N = normalize(vNor);
    vec3 V = normalize(uCam - vPos);
    float borde = 1.0 - abs(dot(N, V));
    float barrido = 0.70 + 0.30 * sin(vPos.y * 7.0 - uTiempo * 2.2);
    float lejos = clamp(1.55 - length(uCam - vPos) * 0.20, 0.35, 1.0);
    vec3 col = vec3(0.30, 1.00, 0.90) * uTinte * (0.80 + 0.55 * borde * uRimFuerza) * barrido * lejos;
    fragColor = vec4(col, 1.0);
}
"""

FS_FAMILIAS = {"alambre": FS_ALAMBRE, "esmalte": FS_ESMALTE, "obsidiana": FS_OBSIDIANA, "tex": FS_TEX, "holo": FS_HOLO, "cromo": FS_CROMO}


# ---------------------------------------------------------------------------
# Camera and light
# ---------------------------------------------------------------------------


class Camara:
    """Perspective camera. By default: at (0,0,4) looking at the origin, vertical fov 40 degrees."""

    def __init__(self, ojo=(0.0, 0.0, 4.0), objetivo=(0.0, 0.0, 0.0), arriba=(0.0, 1.0, 0.0),
                 fov=40.0, cerca=0.25, lejos=16.0):
        self.ojo, self.objetivo, self.arriba = tuple(ojo), tuple(objetivo), tuple(arriba)
        self.fov, self.cerca, self.lejos = float(fov), float(cerca), float(lejos)

    def matriz_vista(self):
        return mat_mirar(self.ojo, self.objetivo, self.arriba)

    def matriz_proyeccion(self, aspecto):
        return mat_perspectiva(self.fov, aspecto, self.cerca, self.lejos)

    def distancia(self):
        return math.sqrt(sum((self.ojo[i] - self.objetivo[i]) ** 2 for i in range(3)))


class Luz:
    """Directional light (azimuth and elevation in degrees) plus ambient light."""

    def __init__(self, acimut=35.0, elevacion=40.0, color=(1.0, 0.97, 0.92), intensidad=1.0,
                 ambiente=0.20):
        self.acimut, self.elevacion = float(acimut), float(elevacion)
        self.color, self.intensidad, self.ambiente = tuple(color), float(intensidad), float(ambiente)

    def direccion(self):
        """Unit vector TOWARD the light. Azimuth 0 = from the camera (+z), 90 = from +x."""
        a, e = math.radians(self.acimut), math.radians(self.elevacion)
        return (math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))


# ---------------------------------------------------------------------------
# Mesh in GPU and scene
# ---------------------------------------------------------------------------

_TIPOS_INDICE = {"H": "GL_UNSIGNED_SHORT", "I": "GL_UNSIGNED_INT"}


def _carray(tipo_c, arr):
    """ctypes view (no copy) of an array.array, valid as `data` for glBufferData."""
    return (tipo_c * len(arr)).from_buffer(arr)


class MallaGL:
    """Mesh uploaded to GPU: a VAO with an interleaved VBO and an IBO (16 or 32 bits)."""

    def __init__(self, gl, datos):
        self.gl = gl
        self.nombre = datos.nombre
        self.triangulos = datos.triangulos
        self.n_indices = len(datos.indices)
        self.tipo_indice = datos.tipo_indice()
        self.vao = self.vbo = self.ibo = 0
        self.vao_lineas = self.ibo_lineas = 0
        self.n_lineas = 0
        self._datos_cpu = datos                         # to build the edges the first time they are requested
        try:
            self._subir(datos)
        except Exception:
            self.liberar()
            raise

    def _datos(self, objetivo, arr, tipo_c):
        gl = self.gl
        nbytes = len(arr) * ctypes.sizeof(tipo_c)
        try:
            gl.glBufferData(objetivo, nbytes, _carray(tipo_c, arr), gl.GL_STATIC_DRAW)
        except (TypeError, ctypes.ArgumentError):
            gl.glBufferData(objetivo, nbytes, arr.tobytes(), gl.GL_STATIC_DRAW)

    def _subir(self, datos):
        gl = self.gl
        try:
            previo = _entero(gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING))    # to not leave VAO 0 bound
        except Exception:
            previo = 0
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        self._datos(gl.GL_ARRAY_BUFFER, datos.entrelazado(), ctypes.c_float)
        paso = 32
        for loc, comp, desplazamiento in ((0, 3, 0), (1, 3, 12), (2, 2, 24)):
            gl.glEnableVertexAttribArray(loc)
            gl.glVertexAttribPointer(loc, comp, gl.GL_FLOAT, gl.GL_FALSE, paso, ctypes.c_void_p(desplazamiento))
        self.ibo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, self.ibo)        # queda dentro del VAO
        self._datos(gl.GL_ELEMENT_ARRAY_BUFFER, datos.indices_gl(),
                    ctypes.c_ushort if self.tipo_indice == "H" else ctypes.c_uint)
        gl.glBindVertexArray(previo)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)

    def dibujar(self):
        gl = self.gl
        gl.glBindVertexArray(self.vao)
        gl.glDrawElements(gl.GL_TRIANGLES, self.n_indices, getattr(gl, _TIPOS_INDICE[self.tipo_indice]),
                          ctypes.c_void_p(0))

    def _aristas(self):
        """Unique edges of the mesh as pairs of indices. Duplicated vertices by seams or by
        flat faces (same position) count as one, so there are no double lines."""
        d = self._datos_cpu
        pos = d.posiciones
        canon, primero = {}, []
        for i in range(d.n_vertices):
            clave = (round(pos[3 * i], 4), round(pos[3 * i + 1], 4), round(pos[3 * i + 2], 4))
            primero.append(canon.setdefault(clave, i))
        vistas, salida = set(), []
        ind = d.indices
        for t in range(0, len(ind), 3):
            a, b, c = primero[ind[t]], primero[ind[t + 1]], primero[ind[t + 2]]
            for u, v in ((a, b), (b, c), (c, a)):
                if u != v:
                    par = (u, v) if u < v else (v, u)
                    if par not in vistas:
                        vistas.add(par)
                        salida.extend(par)
        return salida

    def _subir_lineas(self):
        gl = self.gl
        aristas = self._aristas()
        self.n_lineas = len(aristas)
        tipo = self.tipo_indice
        try:
            previo = _entero(gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING))
        except Exception:
            previo = 0
        self.vao_lineas = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao_lineas)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        for loc, comp, desplazamiento in ((0, 3, 0), (1, 3, 12), (2, 2, 24)):
            gl.glEnableVertexAttribArray(loc)
            gl.glVertexAttribPointer(loc, comp, gl.GL_FLOAT, gl.GL_FALSE, 32, ctypes.c_void_p(desplazamiento))
        self.ibo_lineas = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, self.ibo_lineas)
        self._datos(gl.GL_ELEMENT_ARRAY_BUFFER, array.array(tipo, aristas),
                    ctypes.c_ushort if tipo == "H" else ctypes.c_uint)
        gl.glBindVertexArray(previo)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)

    def dibujar_lineas(self):
        """Draws the edges of the mesh (GL_LINES) in one call; builds them the first time."""
        gl = self.gl
        if not self.vao_lineas:
            self._subir_lineas()
        gl.glBindVertexArray(self.vao_lineas)
        gl.glDrawElements(_cte(gl, "GL_LINES"), self.n_lineas, getattr(gl, _TIPOS_INDICE[self.tipo_indice]),
                          ctypes.c_void_p(0))

    def liberar(self):
        gl = self.gl
        _borrar(gl, "VertexArrays", self.vao)
        _borrar(gl, "VertexArrays", self.vao_lineas)
        _borrar(gl, "Buffers", self.vbo)
        _borrar(gl, "Buffers", self.ibo)
        _borrar(gl, "Buffers", self.ibo_lineas)
        self.vao = self.vbo = self.ibo = self.vao_lineas = self.ibo_lineas = 0
        self._datos_cpu = None


def _muestras_por_defecto():
    try:
        return int(os.environ.get("SHADERDESK_MSAA", "4"))
    except ValueError:
        return 4


class Escena3D:
    """Reusable 3D Scene: own destination with depth, camera, light, materials and meshes.

    Usage: esc.comenzar(); esc.dibujar_malla(mesh, model, material); tex = esc.terminar()."""

    def __init__(self, gl, ancho, alto, muestras=None):
        self.gl = gl
        self.ancho, self.alto = int(ancho), int(alto)
        self.camara = Camara()
        self.luz = Luz()
        self.tiempo = 0.0
        self.errores = {}                       # clave -> mensaje (compilaciones, texturas)
        self.cache = CacheMallas()
        self._programas = {}                    # familia -> (programa, {uniform: loc})
        self._texturas = {}                     # PPM file -> texture id
        self._guardado = None
        self._dibujos = 0
        self.tex = 0
        self._fbo = self._fbo_msaa = 0
        self._rb_prof = self._rb_color = self._rb_prof_msaa = 0
        self.muestras = 0
        try:
            self._crear_destino(_muestras_por_defecto() if muestras is None else int(muestras))
        except Exception:
            self.liberar()
            raise

    # --- destino ---
    def _crear_destino(self, muestras):
        """Creates texture + FBO(s) and leaves FBO, renderbuffer, and texture linked as they were."""
        gl = self.gl
        previos = []
        for pname, enlazar, objetivo in (("GL_FRAMEBUFFER_BINDING", "glBindFramebuffer", "GL_FRAMEBUFFER"),
                                         ("GL_RENDERBUFFER_BINDING", "glBindRenderbuffer", "GL_RENDERBUFFER"),
                                         ("GL_TEXTURE_BINDING_2D", "glBindTexture", "GL_TEXTURE_2D")):
            try:
                previos.append((enlazar, objetivo, _entero(gl.glGetIntegerv(getattr(gl, pname)))))
            except Exception:
                pass
        try:
            self._crear_destino_gl(muestras)
        finally:
            for enlazar, objetivo, valor in previos:
                try:
                    getattr(gl, enlazar)(getattr(gl, objetivo), valor)
                except Exception:
                    pass

    def _crear_destino_gl(self, muestras):
        gl = self.gl
        from decks import crear_textura
        self.tex = crear_textura(gl, self.ancho, self.alto)
        self._fbo = gl.glGenFramebuffers(1)
        if muestras > 1:
            try:
                self._destino_msaa(muestras)
                return
            except Exception as e:
                _log("object: no MSAA (%s)" % e)
                self._liberar_destino_msaa()
                try:
                    gl.glGetError()                     # clears the pending error of the attempt
                except Exception:
                    pass
        self.muestras = 0
        self._destino_directo()

    def _destino_directo(self):
        """Color texture + depth renderbuffer in a single FBO."""
        gl = self.gl
        self._rb_prof = gl.glGenRenderbuffers(1)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self._rb_prof)
        gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT16, self.ancho, self.alto)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.tex, 0)
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, self._rb_prof)
        self._comprobar("destino")

    def _destino_msaa(self, muestras):
        """Multisample FBO (color + depth in renderbuffers) and resolution FBO (texture)."""
        gl = self.gl
        try:
            maximo = _entero(gl.glGetIntegerv(gl.GL_MAX_SAMPLES))
        except Exception:
            maximo = muestras
        muestras = max(2, min(muestras, maximo))
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.tex, 0)
        self._comprobar("resolucion")
        self._fbo_msaa = gl.glGenFramebuffers(1)
        self._rb_color = gl.glGenRenderbuffers(1)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self._rb_color)
        gl.glRenderbufferStorageMultisample(gl.GL_RENDERBUFFER, muestras, gl.GL_RGBA8, self.ancho, self.alto)
        self._rb_prof_msaa = gl.glGenRenderbuffers(1)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self._rb_prof_msaa)
        gl.glRenderbufferStorageMultisample(gl.GL_RENDERBUFFER, muestras, gl.GL_DEPTH_COMPONENT16,
                                            self.ancho, self.alto)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo_msaa)
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_RENDERBUFFER, self._rb_color)
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER,
                                     self._rb_prof_msaa)
        self._comprobar("multimuestra")
        self.muestras = muestras

    def _comprobar(self, que):
        gl = self.gl
        estado = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        if estado != gl.GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError("FBO %s incompleto (0x%x)" % (que, int(estado)))

    def _liberar_destino_msaa(self):
        gl = self.gl
        _borrar(gl, "Framebuffers", self._fbo_msaa)
        _borrar(gl, "Renderbuffers", self._rb_color)
        _borrar(gl, "Renderbuffers", self._rb_prof_msaa)
        self._fbo_msaa = self._rb_color = self._rb_prof_msaa = 0
        self.muestras = 0

    # --- programs and textures ---
    def _programa(self, familia):
        """(program, locs) of the family; if compilation fails, it falls back to 'tex' and notes it."""
        if familia in self._programas:
            return self._programas[familia]
        try:
            prog = compilar_programa(self.gl, VS_OBJETO, FS_FAMILIAS[familia])
        except Exception as e:
            self.errores["shader " + familia] = "%s: %s" % (familia, str(e).strip().splitlines()[0][:200])
            _log("object: " + self.errores["shader " + familia])
            if familia == "tex":
                raise
            self._programas[familia] = self._programa("tex")
            return self._programas[familia]
        self._programas[familia] = (prog, {})
        return self._programas[familia]

    def _loc(self, programa, nombre):
        prog, locs = programa
        if nombre not in locs:
            locs[nombre] = self.gl.glGetUniformLocation(prog, nombre)
        return locs[nombre]

    def _textura(self, fichero, filtro):
        """PPM texture of assets/ (cached); if it fails, a 1x1 white one and the error is recorded."""
        if fichero in self._texturas:
            return self._texturas[fichero]
        gl = self.gl
        try:
            ancho, alto, pix = leer_ppm(os.path.join(CARPETA_ASSETS, fichero))
        except Exception as e:
            self.errores["textura " + fichero] = "%s: %s" % (fichero, e)
            _log("object: " + self.errores["textura " + fichero])
            ancho, alto, pix = 1, 1, b"\xff\xff\xff"
        tex = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGB, ancho, alto, 0, gl.GL_RGB, gl.GL_UNSIGNED_BYTE, pix)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_REPEAT)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_REPEAT)
        if filtro == "nearest":
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
        else:
            gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        self._texturas[fichero] = tex
        return tex

    # --- mallas ---
    def malla_obj(self, clave, ruta):
        """MeshGL from OBJ `ruta` (LRU cache by `clave`). Raises ValueError/OSError if it fails."""
        return self.cache.obtener(clave, lambda: MallaGL(self.gl, cargar_obj(ruta)))

    def subir_malla(self, datos):
        """MeshGL from own MeshData. Who uploads it must call malla.liberar()."""
        return MallaGL(self.gl, datos)

    # --- scene utilities ---
    @staticmethod
    def matriz_modelo(pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), escala=1.0, pose=None):
        """T(pos) * Rz * Rx * Ry * S(scale) * pose, with rot in degrees (rx, ry, rz).

        Ry rotates the object around its own vertical axis (turntable), Rx tilts it, and Rz
        rolls it over the camera axis. `pose` is an optional matrix (base orientation)."""
        m = mat_mul(mat_rot_z(rot[2]), mat_mul(mat_rot_x(rot[0]), mat_rot_y(rot[1])))
        m = mat_mul(m, mat_escala(escala))
        if pose is not None:
            m = mat_mul(m, pose)
        return mat_mul(mat_traslacion(pos[0], pos[1], pos[2]), m)

    def posicion_pantalla(self, x, y):
        """World position on the plane z = target.z of the screen point (x, y) in -1..1."""
        d = self.camara.distancia()
        semialto = d * math.tan(math.radians(self.camara.fov) * 0.5)
        return (x * semialto * self.ancho / float(self.alto), y * semialto, self.camara.objetivo[2])

    # --- frame ---
    def comenzar(self, tiempo=0.0):
        """Link the own destination, clear (0,0,0,0), and activate the depth test."""
        gl = self.gl
        self.tiempo = float(tiempo)
        try:
            vao = _entero(gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING))
        except Exception:
            vao = 0
        try:
            fbo = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        except Exception:
            fbo = 0
        try:
            vp = tuple(int(v) for v in gl.glGetIntegerv(gl.GL_VIEWPORT))
            if len(vp) != 4:
                raise ValueError("viewport")
        except Exception:
            vp = (0, 0, self.ancho, self.alto)
        self._guardado = (fbo, vao, vp)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo_msaa or self._fbo)
        gl.glViewport(0, 0, self.ancho, self.alto)
        gl.glDisable(gl.GL_BLEND)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        self._dibujos = 0

    def dibujar_malla(self, malla, modelo, material=MATERIAL_POR_DEFECTO, tinte=None, pulso=0.0):
        """Draws `malla` (MallaGL) with the `modelo` matrix and the material, in ONE drawing call.

        tint: rgb that multiplies the texture (tex families) or gives the color (hologram, chrome);
        white by default. pulse (0..1) reinforces the Fresnel edge."""
        gl = self.gl
        mat = MATERIALES.get(material) or MATERIALES[MATERIAL_POR_DEFECTO]
        programa = self._programa(mat["familia"])
        prog = programa[0]
        if tinte is None:
            tinte = (1.0, 1.0, 1.0)
        aspecto = self.ancho / float(self.alto)
        vp = mat_mul(self.camara.matriz_proyeccion(aspecto), self.camara.matriz_vista())
        mvp = mat_mul(vp, modelo)
        luz = self.luz
        ldir = luz.direccion()
        gl.glUseProgram(prog)
        self._mat4(programa, "uMVP", mvp)
        self._mat4(programa, "uModelo", modelo)
        self._mat3(programa, "uNormal", mat_normal(modelo))
        self._v3(programa, "uCam", self.camara.ojo)
        self._v3(programa, "uLuz", ldir)
        self._v3(programa, "uColorLuz", [c * luz.intensidad for c in luz.color])
        self._v3(programa, "uAmbiente", [c * luz.ambiente for c in luz.color])
        self._v3(programa, "uTinte", tinte)
        self._f(programa, "uTiempo", self.tiempo)
        self._f(programa, "uRimFuerza", mat.get("rim_fuerza", 1.0) * (1.0 + 0.8 * max(0.0, min(1.0, pulso))))
        if mat["familia"] == "tex":
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._textura(mat["textura"], mat["filtro"]))
            loc = self._loc(programa, "uTex")
            if loc >= 0:
                gl.glUniform1i(loc, 0)
            self._f(programa, "uUvEscala", mat["uv"])
            self._f(programa, "uEspecular", mat["especular"])
            self._f(programa, "uBrillo", mat["brillo"])
            self._f(programa, "uMetal", mat["metal"])
            self._v3(programa, "uRim", mat["rim"])
        if mat["familia"] == "alambre":
            if not mat.get("transparente"):
                # hidden line: the fill only writes depth (a little bit back) and covers what's behind
                gl.glColorMask(gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE)
                gl.glEnable(_cte(gl, "GL_POLYGON_OFFSET_FILL"))
                gl.glPolygonOffset(1.0, 1.0)
                try:
                    malla.dibujar()
                finally:
                    gl.glDisable(_cte(gl, "GL_POLYGON_OFFSET_FILL"))
                    gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)
            malla.dibujar_lineas()
        else:
            malla.dibujar()
        self._dibujos += 1

    def terminar(self):
        """Resolves MSAA, restores the GL state of the caller and returns the scene texture."""
        gl = self.gl
        gl.glDisable(gl.GL_DEPTH_TEST)
        try:
            if self._fbo_msaa:
                gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self._fbo_msaa)
                gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self._fbo)
                gl.glBlitFramebuffer(0, 0, self.ancho, self.alto, 0, 0, self.ancho, self.alto,
                                     gl.GL_COLOR_BUFFER_BIT, gl.GL_NEAREST)
        finally:
            fbo, vao, vp = self._guardado or (0, 0, (0, 0, self.ancho, self.alto))
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
            gl.glBindVertexArray(vao)
            gl.glViewport(int(vp[0]), int(vp[1]), int(vp[2]), int(vp[3]))
            self._guardado = None
        return self.tex

    def liberar(self):
        gl = self.gl
        self.cache.vaciar()
        for prog, _ in {id(p): p for p in self._programas.values()}.values():
            try:
                gl.glDeleteProgram(prog)
            except Exception:
                pass
        self._programas = {}
        for tex in self._texturas.values():
            _borrar(gl, "Textures", tex)
        self._texturas = {}
        self._liberar_destino_msaa()
        _borrar(gl, "Renderbuffers", self._rb_prof)
        _borrar(gl, "Framebuffers", self._fbo)
        _borrar(gl, "Textures", self.tex)
        self._rb_prof = self._fbo = self.tex = 0

    # --- uniforms (loc -1 = compiler removes it: ignored) ---
    def _f(self, programa, nombre, v):
        loc = self._loc(programa, nombre)
        if loc >= 0:
            self.gl.glUniform1f(loc, float(v))

    def _v3(self, programa, nombre, v):
        loc = self._loc(programa, nombre)
        if loc >= 0:
            self.gl.glUniform3f(loc, float(v[0]), float(v[1]), float(v[2]))

    def _mat4(self, programa, nombre, m):
        loc = self._loc(programa, nombre)
        if loc >= 0:
            self._matriz(self.gl.glUniformMatrix4fv, loc, m)

    def _mat3(self, programa, nombre, m):
        loc = self._loc(programa, nombre)
        if loc >= 0:
            self._matriz(self.gl.glUniformMatrix3fv, loc, m)

    @staticmethod
    def _matriz(fn, loc, m):
        arr = (ctypes.c_float * len(m))(*m)
        try:
            fn(loc, 1, False, arr)
        except (TypeError, ctypes.ArgumentError):
            fn(loc, 1, False, list(m))


# ---------------------------------------------------------------------------
# "object" deck source
# ---------------------------------------------------------------------------

# Base orientation of each model (degrees rx, ry, rz) applied BEFORE the user's rotation:
# the torus wheel looks at the camera and terrain is a horizontal disk, so they are tilted.
POSES = {
    "beveled_cube": (24.0, 0.0, 12.0),
    "torus": (62.0, 0.0, 0.0),
    "terrain": (52.0, 0.0, 0.0),
    "prism": (14.0, 0.0, 0.0),
    "trefoil_knot": (18.0, 0.0, 0.0),
}

_DEFECTOS = dict(model="torus", material=MATERIAL_POR_DEFECTO, rotX=0.0, rotY=0.0, rotZ=0.0, scale=1.0,
                 posX=0.0, posY=0.0, spin=0.0, pulse=0.0, luz=35.0, hue=0.5, level=0.7)
_RANGOS = dict(rotX=(-720.0, 720.0), rotY=(-720.0, 720.0), rotZ=(-720.0, 720.0), scale=(0.05, ESCALA_MAX),
               posX=(-1.0, 1.0), posY=(-1.0, 1.0), spin=(-2.0, 2.0), pulse=(0.0, 1.0), luz=(-720.0, 720.0),
               hue=(0.0, 1.0), level=(0.0, 1.0))


def leer_parametros(params):
    """Extracts and sanitizes the layer parameters from the Store: bounded numbers (NaN/inf/noise ->
    default value), valid material, `model` as is (validated on load)."""
    out = {}
    for clave, defecto in _DEFECTOS.items():
        v = params.get(clave, defecto)
        if clave in ("model", "material"):
            out[clave] = v if isinstance(v, str) else defecto
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            v = defecto
        lo, hi = _RANGOS[clave]
        out[clave] = min(hi, max(lo, float(v)))
    if out["material"] not in MATERIALES:
        out["material"] = MATERIAL_POR_DEFECTO
    return out


class Objeto3D(DeckSource):
    """Source of deck "object": an OBJ with material, auto rotation, pulse and light (see docstring)."""

    nombre = "object"

    def __init__(self):
        self.gl = None
        self.escena = None
        self.muestras_solicitadas = None
        self._modelo = None            # name of the model whose mesh is being drawn
        self._material = None          # material with which the last frame was drawn
        self._malla = None
        self._triangulos = 0
        self._fallidos = {}            # name -> message (does not retry on each frame)
        self._brand_rev = None         # brand_assets.revision of the meshes and failures above
        self._error_modelo = None
        self._error_render = None
        self._angulo = 0.0             # accumulated auto-rotation (degrees)
        self._pulso = 0.0
        self._ahora = None

    # --- lifecycle ---
    def fabricar_escena(self, gl, w, h):
        return Escena3D(gl, w, h, muestras=self.muestras_solicitadas)

    def init(self, gl, w, h):
        self.gl = gl
        self.escena = self.fabricar_escena(gl, w, h)

    def release(self):
        esc, self.escena = self.escena, None
        self._malla = None
        if esc is not None:
            esc.liberar()

    # --- model ---
    def _elegir_malla(self, nombre):
        """Mesh of `nombre`; if it cannot be loaded, it continues with the previous one (or the default one).
        A missing uploaded logo always shows the default: never somebody else's logo."""
        logo = brand_assets.is_id("logos", nombre)
        if self._brand_rev != brand_assets.revision():          # a logo was replaced or deleted
            self._brand_rev = brand_assets.revision()
            self._fallidos = {k: v for k, v in self._fallidos.items() if not brand_assets.is_id("logos", k)}
            if brand_assets.is_id("logos", self._modelo):
                self._modelo = self._malla = None
        if nombre != self._modelo and nombre not in self._fallidos:
            ruta = ruta_modelo(nombre)
            try:
                if ruta is None:
                    raise ValueError("unknown model: %r" % (nombre,))
                clave = "%s@%d" % (nombre, self._brand_rev) if logo else nombre
                self._malla = self.escena.malla_obj(clave, ruta)
                self._triangulos = getattr(self._malla, "triangulos", 0)
                self._modelo = nombre
                self._error_modelo = None
            except Exception as e:
                self._fallidos[nombre] = "model %s: %s" % (nombre, e)
                _log("object: " + self._fallidos[nombre])
        if nombre in self._fallidos:
            self._error_modelo = self._fallidos[nombre]
            if self._malla is None or (logo and self._modelo != _DEFECTOS["model"]):
                defecto = _DEFECTOS["model"]
                ruta = ruta_modelo(defecto)
                if ruta is not None and defecto not in self._fallidos:
                    try:
                        self._malla = self.escena.malla_obj(defecto, ruta)
                        self._triangulos = getattr(self._malla, "triangulos", 0)
                        self._modelo = defecto
                    except Exception as e:
                        self._fallidos[defecto] = "model %s: %s" % (defecto, e)
        elif nombre == self._modelo:
            self._error_modelo = None
        return self._malla

    # --- frame ---
    def matriz(self, p, escala_extra=1.0):
        """Model matrix for the already sanitized parameters `p` (with the automatic rotation in self)."""
        esc = self.escena
        pose = POSES.get(self._modelo or p["model"], (0.0, 0.0, 0.0))
        pose_m = mat_mul(mat_rot_z(pose[2]), mat_mul(mat_rot_x(pose[0]), mat_rot_y(pose[1])))
        escala = min(ESCALA_MAX, p["scale"] * (1.0 + PULSO_AMPLITUD * self._pulso))
        centro = esc.posicion_pantalla(p["posX"], p["posY"])
        rot = (p["rotX"], p["rotY"] + self._angulo, p["rotZ"])
        return Escena3D.matriz_modelo(centro, rot, escala * escala_extra, pose_m)

    def _avanzar(self, ctx, p):
        """Integrates the automatic rotation and pulse envelope with the real clock."""
        ahora = float(ctx.ahora)
        dt = 0.0 if self._ahora is None else max(0.0, min(DT_MAX, ahora - self._ahora))
        self._ahora = ahora
        self._angulo = (self._angulo + p["spin"] * GRADOS_POR_SPIN * dt) % 360.0
        if not p["spin"] and brand_assets.is_id("logos", p.get("model")):
            self._angulo = 0.0         # a logo that does not spin faces the front
        self._pulso = max(p["pulse"], self._pulso * math.exp(-PULSO_CAIDA * dt))

    def render(self, ctx):
        esc = self.escena
        if esc is None:
            return None
        p = leer_parametros(ctx.params)
        self._avanzar(ctx, p)
        try:
            malla = self._elegir_malla(p["model"])
            esc.luz.acimut = p["luz"]
            esc.luz.intensidad = 0.45 + 0.9 * p["level"]
            material = p["material"]
            self._material = material
            # the global hue only has procedural materials: copper is copper with any hue
            tinte = None if MATERIALES[material]["familia"] == "tex" else hsv_a_rgb(p["hue"], 0.75, 1.0)
            esc.comenzar(ctx.tiempo)
            try:
                if malla is not None:
                    esc.dibujar_malla(malla, self.matriz(p), material, tinte, self._pulso)
            finally:
                tex = esc.terminar()
            self._error_render = None
            return tex
        except Exception as e:
            msg = "%s: %s" % (type(e).__name__, e)
            if msg != self._error_render:
                self._error_render = msg
                _log("object: failed to draw: " + msg)
            return getattr(esc, "tex", None) or None      # last image of the scene, not the empty FBO

    def estado(self):
        info = {"modelo": self._modelo, "material": self._material, "triangulos": self._triangulos,
                "muestras": getattr(self.escena, "muestras", 0)}
        errores = [e for e in (self._error_modelo, self._error_render) if e]
        errores += list(getattr(self.escena, "errores", {}).values())
        if errores:
            info["error"] = errores[0]
        return info


def _registrar():
    register("object", Objeto3D)


_registrar()
