"""Shader Desk A/B decks: image sources, FBOs and mixing.

This module does not import OpenGL: it receives the `gl` module (PyOpenGL, `from OpenGL import GL`)
in `init(gl, w, h)`, so it can be tested without a GPU using a fake `gl`.

Per-frame flow (orchestrated by `Decks.renderizar`, called from renderer.py):
  1. `mix` decides which decks to draw: mix == 0 only A, mix == 1 only B,
     both in between. If A and B are the same source (and blend is normal) it is drawn once.
  2. Each deck draws its source into its own FBO (RGBA8, output size; created once
     and reused). Sources are shared by name: A=neon and B=neon are ONE
     instance drawn only once (the chosen Shadertoy shader is global).
  3. The final output pass (in renderer.py) samples both textures and mixes them with
     GLSL_COMPOSICION, before applying title, gamma, overlap mask and corners.

SOURCE INTERFACE (what other modules implement, e.g. decks_texture.py):

    class DeckSource:
        def init(self, gl, w, h): ...      # once, with the GL context already active
        def render(self, ctx): ...         # every frame the deck is visible
        def release(self): ...             # when the source stops being used
        def estado(self): ...              # optional: dict with info/errors for /api/state

  * `init(gl, w, h)`: creates programs/textures. `w`,`h` are the output size. If it raises,
    the deck falls back to a placeholder (a discreet warning pattern) and the error goes to the state.
  * `render(ctx)`: the deck FBO is ALREADY bound, with the viewport at (0,0,w,h), and an empty
    VAO is bound (draw with `ctx.dibujar()`: full-screen triangle, vertices from
    gl_VertexID). It must cover ALL pixels. Returns:
        - None: drew into `ctx.fbo`; its texture (`ctx.tex`) is used.
        - an int: id of its own GL_TEXTURE_2D texture (RGBA8), sampled as is
          (if your source has its own FBO, return its color texture).
    If it raises, the show does not break: the error is logged and the deck keeps its last image.
  * `release()`: frees everything created in `init`. Called when the source changes or on shutdown.
  * The instance is created with `clase()` (no arguments) the first time the deck is visible.

`ctx` (class Contexto): gl, ancho, alto, fbo, tex, tiempo (iTime: seconds already scaled by
`speed`), ahora (real clock in seconds), frame, n (count of frames with decks drawn),
params (read-only dict: Store snapshot: hue, level, speed, mix, material, shader...),
hue, level, speed (floats), and the dibujar() method.

REGISTRY: `SOURCES = {name: class}`. The names are those of the deckA/deckB enum in model.py
(neon, texture, object, grid, live). Register with `register("name", Class)` or as a decorator.
Minimal example (a source that paints a color from the hue):

    import decks

    FS = '''#version 300 es
    precision highp float;
    uniform float hue;
    out vec4 fragColor;
    void main() { fragColor = vec4(hue, 0.2, 1.0 - hue, 1.0); }
    '''

    @decks.register("object")
    class Ejemplo(decks.DeckSource):
        def init(self, gl, w, h):
            self.gl = gl
            self.prog = decks.compilar_programa(gl, decks.VERTICE_PANTALLA, FS)
            self.loc = gl.glGetUniformLocation(self.prog, "hue")
        def render(self, ctx):
            self.gl.glUseProgram(self.prog)
            self.gl.glUniform1f(self.loc, ctx.hue)
            ctx.dibujar()
        def release(self):
            self.gl.glDeleteProgram(self.prog)

To make the desk load a new module, add its name to FUENTES_OPCIONALES (one line):
it is imported with try/except, so nothing breaks if it is missing or fails.

MIXING (A and B already rendered, colors in [0,1]; m = mix):
    base = a*(1-m) + b*m                     # linear crossfade ("normal" blend)
    op   = a+b | 1-(1-a)*(1-b) | a*b         # add | screen | multiply (over both images)
    w    = 1 - |2m - 1|                      # 0 at the ends, 1 at m = 0.5
    result = base + (op - base)*w            # "normal" => base
In other words, the blend operation is applied over the weighted crossfade with weight w: m=0 gives
exactly A and m=1 exactly B with any blend (consistent with not drawing the hidden deck),
and at m=0.5 the add/screen/multiply effect is complete. `componer_referencia` is the Python
version of this formula (for tests and tools).
"""
import importlib
import os
import sys
import traceback

import catalog
import touch
from decks_gl import (
    _borrar, _entero, _fijar_viewport, _texto, compilar_programa, compilar_shader, crear_fbo, crear_textura,
)
from decks_glsl import (
    GLSL_COMPOSICION, VERTICE_PANTALLA, _BLIT_FS, _GRID_FS, _MARCADOR_FS, _PREAMBULO_SHADERTOY, _RESPALDO_MAIN,
)
from effects import KEYS as POST_KEYS

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
RAIZ_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# GL utilities (shared by the sources)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Interface and log
# ---------------------------------------------------------------------------

class DeckSource:
    """Base class of a deck source (see the module documentation)."""

    nombre = "?"
    es_marcador = False

    def init(self, gl, w, h):
        pass

    def render(self, ctx):
        return None

    def release(self):
        pass

    def estado(self):
        return {}


SOURCES = {}


def register(nombre, clase=None):
    """Registers `clase` as source `nombre`. Without `clase` it is used as a decorator."""
    def _poner(c):
        SOURCES[nombre] = c
        return c
    if clase is None:
        return _poner
    return _poner(clase)


class Contexto:
    """Frame data received by sources in render(ctx)."""

    def __init__(self, gl, ancho, alto):
        self.gl = gl
        self.ancho = ancho
        self.alto = alto
        self.fbo = 0
        self.tex = 0
        self.tiempo = 0.0
        self.ahora = 0.0
        self.frame = 0
        self.n = 0
        self.params = {}
        self.hue = 0.0
        self.level = 0.0
        self.speed = 0.0

    def dibujar(self):
        self.gl.glDrawArrays(self.gl.GL_TRIANGLES, 0, 3)


def _log(msg):
    print("[decks] " + msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# Source "neon": the Shadertoy shader of snapshot["shader"]
# ---------------------------------------------------------------------------

_NO_UNIFORMES = frozenset(("shader", "text", "blackout", "freeze", "hue", "speed", "level",
                           "_sceneCutShader", "sceneRevision", *POST_KEYS))

# Hook for decks_texture (task 2.2: iChannel0..3 and multipass buffers): factory(neon, ident,
# source) -> None (the shader does not use channels: always path) | (plan, pass program
# final). It is None if decks_texture was not loaded; then shaders with channels do not compile.
FABRICA_CANALES = None


class Neon(DeckSource):
    """Executes the Shadertoy shader `params["shader"]` with the same uniforms as before
    (iResolution, iMouse, iTime, iFrame, hue, level, speed, blackout and the numeric/
    boolean PARAMS that the shader declares).

    Shader change without jump:
      * the new program is compiled and linked BEFORE discarding the old one; meanwhile the
        old one is still being drawn (no black frame);
      * if it fails, the old one is preserved, the error is in state()["error"] and it is not
        retried until another shader is requested;
      * when changing well, the last image of the old shader is frozen and is mixed over the
        new one during DURACION_FUNDIDO s (a cheap pass, without running two shaders at the same time).
    The compilation occurs in the same render thread (a single GL context): a very heavy
    shader may cost a long frame to link, but never a black one.
    """

    es_marcador = False
    DURACION_FUNDIDO = 0.3

    def __init__(self):
        self.gl = None
        self._prog = None
        self._locs = {}
        self._id = None            # id of the shader actually on screen
        self._pedido = None
        self._fallido = None       # last id that did not compile (not retried)
        self._rev = self._fallido_rev = 0       # catalog.revision of those two ids
        self._error = None
        self._previo = None        # texture with the last frame of the previous shader
        self._fundido_t0 = None
        self._blit = None
        self._ultimo_fbo = None
        self._ultimo_n = -10
        self._plan = None          # passes/channels of the current shader (decks_texture) or None

    # --- carga ---
    def _cargar(self, ident):
        """GLSL source of the id: an imported shader, else shaders/<id>.glsl, else <raiz>/<id>.glsl (e.g. neon)."""
        if catalog.USER_ID_RE.fullmatch(ident) and catalog.user_dir() is not None:
            try:
                return catalog.load_source(catalog.user_dir(), ident)
            except FileNotFoundError:
                pass
        try:
            return catalog.load_source(SHADERS_DIR, ident)
        except FileNotFoundError:
            return catalog.load_source(RAIZ_DIR, ident)

    def _construir(self, fuente):
        return compilar_programa(self.gl, VERTICE_PANTALLA, _PREAMBULO_SHADERTOY + fuente + "\n")

    def _plan_nuevo(self, ident, fuente):
        """(plan or None, final program). With channels/passes, it builds decks_texture."""
        if FABRICA_CANALES is not None:
            hecho = FABRICA_CANALES(self, ident, fuente)
            if hecho is not None:
                return hecho
        return None, self._construir(fuente)

    # --- lifecycle ---
    def init(self, gl, w, h):
        self.gl = gl
        self.ancho, self.alto = w, h

    def release(self):
        gl = self.gl
        if gl is None:
            return
        for prog in (self._prog, self._blit):
            if prog is not None:
                try:
                    gl.glDeleteProgram(prog)
                except Exception:
                    pass
        _borrar(gl, "Textures", self._previo)
        self._prog = self._blit = self._previo = None
        if self._plan is not None:
            self._plan.liberar()
            self._plan = None

    def estado(self):
        info = {"shader": self._id, "pedido": self._pedido, "error": self._error}
        if self._plan is not None:
            info["canales"] = self._plan.estado()
            for key in ("motion", "motionHealthy"):     # of the camera, if the shader uses it
                if key in info["canales"]:
                    info[key] = info["canales"].pop(key)
            if info["canales"].get("aviso"):          # e.g. video without decoder: visible, not an error
                info["aviso"] = info["canales"]["aviso"]
        return info

    # --- shader change ---
    def _cambiar(self, ident, ctx):
        gl = self.gl
        revision = catalog.revision(ident)
        try:
            plan, nuevo = self._plan_nuevo(ident, self._cargar(ident))
        except Exception as e:
            self._fallido, self._fallido_rev = ident, revision
            self._error = "shader %s: %s" % (ident, e)
            _log(self._error)
            if self._prog is None:
                self._arrancar_con_respaldo()
            return
        viejo = self._prog
        if (viejo is not None and not ctx.params.get("_sceneCutShader")
                and self._ultimo_fbo == ctx.fbo and ctx.n - self._ultimo_n == 1):
            self._capturar_previo(ctx)
            self._fundido_t0 = ctx.ahora
        plan_viejo, self._plan = self._plan, plan
        self._prog = nuevo
        self._locs = {}
        self._id = ident
        self._rev = revision
        self._fallido = None
        self._error = None
        if viejo is not None:
            try:
                gl.glDeleteProgram(viejo)
            except Exception:
                pass
        if plan_viejo is not None:
            plan_viejo.liberar()

    def _arrancar_con_respaldo(self):
        self._prog = self._construir(_RESPALDO_MAIN)
        self._locs = {}
        self._id = "(respaldo)"
        if self._plan is not None:
            self._plan.liberar()
            self._plan = None

    def _capturar_previo(self, ctx):
        gl = self.gl
        if self._previo is None:
            self._previo = crear_textura(gl, ctx.ancho, ctx.alto)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._previo)
        gl.glCopyTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, 0, 0, ctx.ancho, ctx.alto)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

    # --- dibujo ---
    def _loc(self, nombre):
        if nombre not in self._locs:
            self._locs[nombre] = self.gl.glGetUniformLocation(self._prog, nombre)
        return self._locs[nombre]

    def render(self, ctx):
        gl = self.gl
        params = ctx.params
        if params.get("_sceneCutShader"):
            self._fundido_t0 = None
        pedido = str(params.get("shader", "neon"))
        self._pedido = pedido
        revision = catalog.revision(pedido)         # an imported shader can be replaced under the same id
        if self._prog is None and self._fallido is None:
            self._cambiar(pedido, ctx)
        elif pedido == self._id and revision == self._rev:
            self._error = None
            self._fallido = None
        elif pedido != self._fallido or revision != self._fallido_rev:
            self._cambiar(pedido, ctx)
        if self._prog is None:
            self._arrancar_con_respaldo()

        plan = self._plan
        if plan is not None:
            plan.pasadas(ctx, self)          # buffers A..D; leaves FBO and viewport as they were
        gl.glUseProgram(self._prog)
        self._subir(ctx, self._loc, plan.iframe if plan is not None else None)
        if plan is not None:
            plan.enlazar(ctx, self._loc)
        ctx.dibujar()
        if plan is not None:
            plan.desenlazar()
        self._ultimo_fbo = ctx.fbo
        self._ultimo_n = ctx.n
        if self._fundido_t0 is not None:
            self._pasar_fundido(ctx)
        return None

    def _subir(self, ctx, loc, frame=None):
        """Always uniforms of the active program; `loc(nombre)` gives the location in the
        active program and `frame` replaces ctx.frame (passed with channels)."""
        gl = self.gl
        params = ctx.params
        gl.glUniform3f(loc("iResolution"), float(ctx.ancho), float(ctx.alto), 1.0)
        gl.glUniform1f(loc("iTime"), ctx.tiempo)
        gl.glUniform1i(loc("iFrame"), int(ctx.frame if frame is None else frame))
        gl.glUniform1f(loc("hue"), ctx.hue)
        gl.glUniform1f(loc("level"), ctx.level)
        gl.glUniform1f(loc("speed"), ctx.speed)
        gl.glUniform1i(loc("blackout"), 1 if params.get("blackout") else 0)
        fingers = params.get("_touch")          # None until somebody touches: then nothing is uploaded
        if fingers is not None:
            touch.upload(gl, loc, fingers, ctx.ancho, ctx.alto)
        for nombre, valor in params.items():
            if nombre in _NO_UNIFORMES:
                continue
            ubicacion = loc(nombre)
            if ubicacion == -1:
                continue
            if isinstance(valor, bool):
                gl.glUniform1i(ubicacion, 1 if valor else 0)
            elif isinstance(valor, (int, float)):
                gl.glUniform1f(ubicacion, float(valor))
            # strings/enums are ignored

    def _pasar_fundido(self, ctx):
        gl = self.gl
        p = (ctx.ahora - self._fundido_t0) / self.DURACION_FUNDIDO
        if p >= 1.0 or p < 0.0 or self._previo is None:
            self._fundido_t0 = None
            return
        alfa = 1.0 - p * p * (3.0 - 2.0 * p)
        if self._blit is None:
            self._blit = compilar_programa(gl, VERTICE_PANTALLA, _BLIT_FS)
        gl.glUseProgram(self._blit)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._previo)
        gl.glUniform1i(gl.glGetUniformLocation(self._blit, "tex"), 0)
        gl.glUniform1f(gl.glGetUniformLocation(self._blit, "alfa"), alfa)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        ctx.dibujar()
        gl.glDisable(gl.GL_BLEND)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)


# ---------------------------------------------------------------------------
# Fuente "grid": rejilla procedural propia (pasillo en perspectiva)
# ---------------------------------------------------------------------------

class _ProgramaSimple(DeckSource):
    """Base for single-fragment shader sources with basic uniforms."""

    FS = ""
    UNIFORMES = ("iResolution", "iTime", "hue", "level", "speed")

    def init(self, gl, w, h):
        self.gl = gl
        self._prog = compilar_programa(gl, VERTICE_PANTALLA, self.FS)
        self._locs = {n: gl.glGetUniformLocation(self._prog, n) for n in self.UNIFORMES}
        self.ancho, self.alto = w, h

    def subir(self, ctx):
        gl, L = self.gl, self._locs
        gl.glUniform3f(L["iResolution"], float(ctx.ancho), float(ctx.alto), 1.0)
        gl.glUniform1f(L["iTime"], ctx.tiempo)
        gl.glUniform1f(L["hue"], ctx.hue)
        gl.glUniform1f(L["level"], ctx.level)
        gl.glUniform1f(L["speed"], ctx.speed)

    def render(self, ctx):
        self.gl.glUseProgram(self._prog)
        self.subir(ctx)
        ctx.dibujar()
        return None

    def release(self):
        prog = getattr(self, "_prog", None)
        if prog is not None:
            try:
                self.gl.glDeleteProgram(prog)
            except Exception:
                pass
            self._prog = None


class Grid(_ProgramaSimple):
    """Perspective grid (floor and ceiling) with flashes: reacts to hue (color),
    level (brightness and line thickness) and speed (via iTime, the advance speed)."""

    FS = _GRID_FS


# ---------------------------------------------------------------------------
# Markers: texture / object / live still not implemented
# ---------------------------------------------------------------------------

class Marcador(_ProgramaSimple):
    """Discrete substitute for a font that does not exist (yet) or failed to start."""

    es_marcador = True
    FS = _MARCADOR_FS


def _clase_marcador(nombre):
    return type("Marker_" + nombre, (Marcador,), {"nombre": nombre})


register("neon", Neon)
register("grid", Grid)
for _nombre in ("texture", "object", "live"):
    register(_nombre, _clase_marcador(_nombre))
del _nombre

# ---------------------------------------------------------------------------
# Mix of A and B
# ---------------------------------------------------------------------------

BLEND_INDICES = {"normal": 0, "add": 1, "screen": 2, "multiply": 3, "over": 4, "mask": 5, "maskluma": 6}
ALPHA_BLENDS = frozenset(("over", "mask", "maskluma"))   # keep A on screen even at mix = 1

# GLSL fragment that renderer.py embeds in the output pass. deckMode: 0 only A, 1 only B,
# 2 mix of A and B, 3 nothing (black). Same calculation as componer_referencia().
def componer_referencia(a, b, mix, blend="normal", ba=1.0):
    """Same formula as GLSL_COMPOSICION; a and b can be floats or numpy arrays. `ba` is the
    alpha of B (only used by over/mask modes); for maskluma, b is the luminance of B."""
    if blend == "over":
        return a + (b - a) * (ba * mix)
    if blend == "mask":
        return a * (1.0 + (ba - 1.0) * mix)
    if blend == "maskluma":
        return a * (1.0 + (b - 1.0) * mix)
    base = a + (b - a) * mix
    if blend == "add":
        op = a + b
    elif blend == "screen":
        op = 1.0 - (1.0 - a) * (1.0 - b)
    elif blend == "multiply":
        op = a * b
    else:
        op = base
    w = 1.0 - abs(2.0 * mix - 1.0)
    return base + (op - base) * w


class Resultado:
    """What samples the output pass: mode ("A", "B", "AB"), textures and parameters."""

    def __init__(self, modo, tex_a, tex_b, mix, blend):
        self.modo = modo
        self.tex_a = tex_a
        self.tex_b = tex_b
        self.mix = mix
        self.blend = blend            # index of BLEND_INDICES

    def __repr__(self):
        return "Result(%s, a=%s, b=%s, mix=%.3f, blend=%d)" % (
            self.modo, self.tex_a, self.tex_b, self.mix, self.blend)


# ---------------------------------------------------------------------------
# Decks manager
# ---------------------------------------------------------------------------

class _Entrada:
    def __init__(self, nombre, inst, marcador, error):
        self.nombre = nombre
        self.inst = inst
        self.marcador = marcador
        self.error = error
        self.log = None


def _clamp01(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0.0
    if v != v:
        return 0.0
    return min(1.0, max(0.0, v))


class Decks:
    """Two decks (A and B) with their FBO, their sources and the decision of what to draw each frame."""

    EPS = 1e-3          # |mix| below/above this is treated as 0/1 (the other is not drawn)

    def __init__(self, gl, ancho, alto, registro=None, msaa=None):
        self.msaa = msaa
        self.gl = gl
        self.ancho = int(ancho)
        self.alto = int(alto)
        self.registro = SOURCES if registro is None else registro
        self._ent = {}              # source name -> _Input (shared instance)
        self._fbos = {}             # "A"/"B" -> (fbo, textura)
        self._ctx = Contexto(gl, self.ancho, self.alto)
        self._n = 0
        self._pedidas = {}
        self._renderiza = {"A": False, "B": False}
        self._mix = 0.0
        self._blend = "normal"
        self._modo = "A"
        self._layers = None

    # --- instancias ---
    def _entrada(self, nombre):
        ent = self._ent.get(nombre)
        if ent is not None:
            return ent
        clase = self.registro.get(nombre)
        inst, error = None, None
        if clase is None:
            error = "unknown source: %s" % nombre
        else:
            try:
                inst = clase()
                if self.msaa is not None and hasattr(inst, "muestras_solicitadas"):
                    inst.muestras_solicitadas = self.msaa
                inst.init(self.gl, self.ancho, self.alto)
            except Exception as e:
                error = "init of %s: %s" % (nombre, e)
                traceback.print_exc()
                self._soltar(inst)
                inst = None
        marcador = inst is None or bool(getattr(inst, "es_marcador", False))
        if inst is None:
            inst = Marcador()
            inst.init(self.gl, self.ancho, self.alto)
        ent = _Entrada(nombre, inst, marcador, error)
        if error:
            _log(error)
        self._ent[nombre] = ent
        return ent

    @staticmethod
    def _soltar(inst):
        if inst is None:
            return
        try:
            inst.release()
        except Exception:
            traceback.print_exc()

    def _liberar_entrada(self, nombre):
        ent = self._ent.pop(nombre, None)
        if ent is not None:
            self._soltar(ent.inst)

    def _fbo(self, slot):
        if slot not in self._fbos:
            self._fbos[slot] = crear_fbo(self.gl, self.ancho, self.alto)
        return self._fbos[slot]

    # --- frame ---
    def renderizar(self, params, tiempo, ahora, frame, vao=None):
        """Draws the necessary decks and returns a Result. Restores FBO and viewport."""
        gl = self.gl
        if params.get("_layers"):
            if self._layers is None:
                for source in list(self._ent):
                    self._liberar_entrada(source)
                from layers_gl import LayerCompositor
                self._layers = LayerCompositor(gl, self.ancho, self.alto, msaa=self.msaa, registro=self.registro)
            texture = self._layers.render(params, tiempo, ahora, frame, vao)
            return Resultado("A", texture, texture, 0.0, 0)
        if self._layers is not None:
            self._layers.release()
            self._layers = None
        nombre_a = str(params.get("deckA", "neon"))
        nombre_b = str(params.get("deckB", "object"))
        mix = _clamp01(params.get("mix", 0.0))
        blend = str(params.get("blend", "normal"))
        idx = BLEND_INDICES.get(blend, 0)

        if mix <= self.EPS:
            modo = "A"
        elif mix >= 1.0 - self.EPS:
            modo = "B"
        else:
            modo = "AB"
        if blend in ALPHA_BLENDS and mix > self.EPS:
            modo = "AB"         # B is a cutout over/through A: A must stay rendered even at mix = 1
        if modo == "AB" and nombre_a == nombre_b and idx == 0:
            modo = "A"          # the fade of an image with itself is that image

        for nombre in [n for n in self._ent if n not in (nombre_a, nombre_b)]:
            self._liberar_entrada(nombre)

        necesarios = []
        if modo in ("A", "AB"):
            necesarios.append(("A", nombre_a))
        if modo == "B" or (modo == "AB" and nombre_b != nombre_a):
            necesarios.append(("B", nombre_b))

        self._pedidas = {"A": nombre_a, "B": nombre_b}
        self._renderiza = {"A": modo in ("A", "AB"), "B": modo in ("B", "AB")}
        self._mix, self._blend, self._modo = mix, blend, modo

        ctx = self._ctx
        self._n += 1
        ctx.n = self._n
        ctx.tiempo = float(tiempo)
        ctx.ahora = float(ahora)
        ctx.frame = int(frame)
        ctx.params = params
        ctx.hue = _fnum(params.get("hue"))
        ctx.level = _fnum(params.get("level"))
        ctx.speed = _fnum(params.get("speed"))

        fb_previo, vp_previo = self._guardar_estado()
        tex = {}
        try:
            if vao is not None:
                gl.glBindVertexArray(vao)
            for slot, nombre in necesarios:
                tex[slot] = self._dibujar_slot(slot, nombre, ctx)
        finally:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fb_previo)
            _fijar_viewport(gl, vp_previo)
            gl.glActiveTexture(gl.GL_TEXTURE0)

        if modo == "A":
            return Resultado(modo, tex["A"], tex["A"], mix, idx)
        if modo == "B":
            return Resultado(modo, tex["B"], tex["B"], mix, idx)
        return Resultado(modo, tex["A"], tex.get("B", tex["A"]), mix, idx)

    def _guardar_estado(self):
        gl = self.gl
        try:
            fb = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        except Exception:
            fb = 0
        try:
            vp = tuple(int(x) for x in gl.glGetIntegerv(gl.GL_VIEWPORT))
            if len(vp) != 4:
                raise ValueError("viewport")
        except Exception:
            vp = (0, 0, self.ancho, self.alto)
        return fb, vp

    def _dibujar_slot(self, slot, nombre, ctx):
        gl = self.gl
        ent = self._entrada(nombre)
        fbo, tex = self._fbo(slot)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
        gl.glViewport(0, 0, self.ancho, self.alto)
        ctx.fbo, ctx.tex = fbo, tex
        try:
            res = ent.inst.render(ctx)
        except Exception as e:
            msg = "render of %s: %s" % (nombre, e)
            ent.error = msg
            if ent.log != msg:
                ent.log = msg
                _log(msg)
                traceback.print_exc()
            return tex          # preserves the last image of the FBO (no blackout or drop)
        if ent.error and ent.error.startswith("render of "):
            ent.error = None
            ent.log = None
        if res is None or isinstance(res, bool):
            return tex
        try:
            return int(res)
        except (TypeError, ValueError):
            return tex

    # --- state for /api/state ---
    def estado(self):
        if self._layers is not None:
            return self._layers.estado()
        decks, errores = {}, []
        for slot in ("A", "B"):
            nombre = self._pedidas.get(slot)
            if nombre is None:
                continue
            ent = self._ent.get(nombre)
            if ent is not None:
                marcador, error = ent.marcador, ent.error
            else:
                clase = self.registro.get(nombre)
                marcador = clase is None or bool(getattr(clase, "es_marcador", False))
                error = None
            decks[slot] = {
                "pedida": nombre,
                "activa": "marcador" if marcador else nombre,
                "renderiza": self._renderiza.get(slot, False),
                "error": error,
            }
            if error:
                errores.append(error)
        fuentes = {}
        for nombre, ent in self._ent.items():
            try:
                info = ent.inst.estado()
            except Exception:
                info = {}
            if info:
                fuentes[nombre] = info
                if info.get("error"):
                    errores.append(str(info["error"]))
        return {
            "decks": decks,
            "mix": round(self._mix, 4),
            "blend": self._blend,
            "modo": self._modo,
            "fuentes": fuentes,
            "error": errores[0] if errores else None,
        }

    def reset_layer_history(self):
        if self._layers is not None:
            self._layers.reset_history()

    def liberar(self):
        if self._layers is not None:
            self._layers.release()
            self._layers = None
        for nombre in list(self._ent):
            self._liberar_entrada(nombre)
        for fbo, tex in self._fbos.values():
            _borrar(self.gl, "Framebuffers", fbo)
            _borrar(self.gl, "Textures", tex)
        self._fbos = {}


def _fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# Optional sources from other modules (one line per new module)
# ---------------------------------------------------------------------------

FUENTES_OPCIONALES = ["decks_texture", "decks_object", "decks_text", "decks_sprite"]


def cargar_opcionales(modulos=None):
    """Import the source modules; if they do not exist, they are ignored, if they fail, the error is logged."""
    cargados = []
    for nombre in (FUENTES_OPCIONALES if modulos is None else modulos):
        try:
            importlib.import_module(nombre)
            cargados.append(nombre)
        except ImportError as e:
            if getattr(e, "name", None) != nombre:     # missing a dependency WITHIN the module
                _log("optional source %s not loaded: %s" % (nombre, e))
        except Exception as e:
            _log("optional source %s failed to import: %s" % (nombre, e))
            traceback.print_exc()
    return cargados


cargar_opcionales()
