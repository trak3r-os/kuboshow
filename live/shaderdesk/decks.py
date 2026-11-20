"""Decks A/B del Shader Desk: fuentes de imagen, FBOs y mezcla.

Este modulo no importa OpenGL: recibe el modulo `gl` (PyOpenGL, `from OpenGL import GL`)
en `init(gl, w, h)`, de modo que se puede probar sin GPU con un `gl` falso.

Flujo por fotograma (lo orquesta `Decks.renderizar`, llamado desde renderer.py):
  1. Segun `mix` se decide que decks hay que dibujar: mix == 0 solo A, mix == 1 solo B,
     entre medias los dos. Si A y B son la misma fuente (y blend normal) se dibuja una vez.
  2. Cada deck dibuja su fuente en su propio FBO (RGBA8, tamano de salida; se crean una vez
     y se reutilizan). Las fuentes son compartidas por nombre: A=neon y B=neon son UNA
     instancia que se dibuja una sola vez (el shader Shadertoy elegido es global).
  3. La pasada final de salida (en renderer.py) muestrea las dos texturas y las mezcla con
     GLSL_COMPOSICION, antes de aplicar titulo, gamma, mascara de solape y esquinas.

INTERFAZ DE UNA FUENTE (lo que implementan otros modulos, p. ej. decks_texture.py):

    class DeckSource:
        def init(self, gl, w, h): ...      # una vez, con el contexto GL ya activo
        def render(self, ctx): ...         # cada fotograma que el deck se vea
        def release(self): ...             # al dejar de usarse la fuente
        def estado(self): ...              # opcional: dict con info/errores para /api/state

  * `init(gl, w, h)`: crea programas/texturas. `w`,`h` son el tamano de salida. Si lanza una
    excepcion, el deck cae a un marcador (patron discreto de aviso) y el error queda en el estado.
  * `render(ctx)`: el FBO del deck YA esta enlazado, con el viewport a (0,0,w,h), y hay un VAO
    vacio enlazado (se dibuja con `ctx.dibujar()`: triangulo a pantalla completa, vertices por
    gl_VertexID). Debe cubrir TODOS los pixeles. Devuelve:
        - None: dibujo en `ctx.fbo`; se usa su textura (`ctx.tex`).
        - un entero: id de una textura GL_TEXTURE_2D propia (RGBA8) que se muestrea tal cual.
          (si tu fuente tiene su propio FBO, devuelve su textura de color).
    Si lanza una excepcion no se rompe el show: se registra y el deck conserva su ultima imagen.
  * `release()`: libera todo lo creado en `init`. Se llama al cambiar de fuente o al cerrar.
  * La instancia se crea con `clase()` (sin argumentos) la primera vez que el deck se ve.

`ctx` (clase Contexto): gl, ancho, alto, fbo, tex, tiempo (iTime: segundos ya escalados por
`speed`), ahora (reloj real en segundos), frame, n (contador de fotogramas con decks dibujados),
params (dict de solo lectura: snapshot de Store: hue, level, speed, mix, material, shader...),
hue, level, speed (floats), y el metodo dibujar().

REGISTRO: `SOURCES = {nombre: clase}`. Los nombres son los del enum deckA/deckB de model.py
(neon, texture, object, grid, live). Se registra con `register("nombre", Clase)` o como decorador.
Ejemplo minimo (una fuente que pinta un color segun el tono):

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

Para que desk cargue un modulo nuevo basta anadir su nombre a FUENTES_OPCIONALES (una linea):
se importa con try/except, de modo que si no existe o falla no se cae nada.

MEZCLA (A y B ya renderizados, colores en [0,1]; m = mix):
    base = a*(1-m) + b*m                     # fundido lineal (blend "normal")
    op   = a+b | 1-(1-a)*(1-b) | a*b         # add | screen | multiply (sobre las dos imagenes)
    w    = 1 - |2m - 1|                      # 0 en los extremos, 1 con m = 0.5
    resultado = base + (op - base)*w         # "normal" => base
Es decir, la operacion de mezcla se aplica sobre el fundido ponderado, con peso w: asi m=0 da
exactamente A y m=1 exactamente B con cualquier blend (coherente con no dibujar el deck oculto),
y con m=0.5 el efecto de add/screen/multiply es completo. `componer_referencia` es la version
en Python de esta formula (para pruebas y herramientas).
"""
import importlib
import os
import sys
import traceback

import catalog
from effects import KEYS as POST_KEYS

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
RAIZ_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Utilidades GL (compartidas por las fuentes)
# ---------------------------------------------------------------------------

VERTICE_PANTALLA = """#version 300 es
precision highp float;
out vec2 vUv;
void main() {
    vec2 p = vec2(float(gl_VertexID == 0 ? -1 : (gl_VertexID == 1 ? 3 : -1)),
                  float(gl_VertexID == 0 ? -1 : (gl_VertexID == 1 ? -1 : 3)));
    vUv = p * 0.5 + 0.5;
    gl_Position = vec4(p, 0.0, 1.0);
}
"""


def _texto(log):
    if isinstance(log, bytes):
        return log.decode("utf-8", "replace")
    return str(log)


def compilar_shader(gl, fuente, tipo):
    """Compila un shader; lanza RuntimeError con el log si falla."""
    shader = gl.glCreateShader(tipo)
    gl.glShaderSource(shader, fuente)
    gl.glCompileShader(shader)
    if not gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
        log = _texto(gl.glGetShaderInfoLog(shader))
        gl.glDeleteShader(shader)
        raise RuntimeError("shader compile failed: " + log)
    return shader


def compilar_programa(gl, fuente_vertice, fuente_fragmento):
    """Compila y enlaza un programa; lanza RuntimeError si algo falla (sin dejar basura GL)."""
    vs = compilar_shader(gl, fuente_vertice, gl.GL_VERTEX_SHADER)
    try:
        fs = compilar_shader(gl, fuente_fragmento, gl.GL_FRAGMENT_SHADER)
    except Exception:
        gl.glDeleteShader(vs)
        raise
    programa = gl.glCreateProgram()
    gl.glAttachShader(programa, vs)
    gl.glAttachShader(programa, fs)
    gl.glLinkProgram(programa)
    ok = gl.glGetProgramiv(programa, gl.GL_LINK_STATUS)
    log = "" if ok else _texto(gl.glGetProgramInfoLog(programa))
    gl.glDeleteShader(vs)
    gl.glDeleteShader(fs)
    if not ok:
        gl.glDeleteProgram(programa)
        raise RuntimeError("program link failed: " + log)
    return programa


def _entero(valor):
    """glGetIntegerv devuelve un escalar o un array de 1 elemento segun la version de PyOpenGL."""
    try:
        return int(valor[0])
    except (TypeError, IndexError):
        return int(valor)


def _borrar(gl, nombre, ident):
    """glDeleteTextures / glDeleteFramebuffers: PyOpenGL admite varias firmas; se prueban las dos."""
    fn = getattr(gl, "glDelete" + nombre, None)
    if fn is None or not ident:
        return
    try:
        fn([ident])
    except Exception:
        try:
            fn(1, [ident])
        except Exception:
            pass


def crear_textura(gl, ancho, alto):
    """Textura RGBA8 ancho x alto, filtro lineal, bordes sujetos (sin datos)."""
    tex = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
    gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, ancho, alto, 0,
                    gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
    return tex


def crear_fbo(gl, ancho, alto):
    """FBO con una textura RGBA8 como color. Devuelve (fbo, textura). Deja enlazado el FBO."""
    tex = crear_textura(gl, ancho, alto)
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex, 0)
    estado = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
    if estado != gl.GL_FRAMEBUFFER_COMPLETE:
        _borrar(gl, "Framebuffers", fbo)
        _borrar(gl, "Textures", tex)
        raise RuntimeError("FBO incompleto (0x%x)" % int(estado))
    return fbo, tex


def _fijar_viewport(gl, vp):
    gl.glViewport(int(vp[0]), int(vp[1]), int(vp[2]), int(vp[3]))


# ---------------------------------------------------------------------------
# Interfaz y registro
# ---------------------------------------------------------------------------

class DeckSource:
    """Clase base de una fuente de deck (ver la documentacion del modulo)."""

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
    """Registra `clase` como fuente `nombre`. Sin `clase` se usa como decorador."""
    def _poner(c):
        SOURCES[nombre] = c
        return c
    if clase is None:
        return _poner
    return _poner(clase)


class Contexto:
    """Datos del fotograma que reciben las fuentes en render(ctx)."""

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
# Fuente "neon": el shader Shadertoy de snapshot["shader"]
# ---------------------------------------------------------------------------

_PREAMBULO_SHADERTOY = """#version 300 es
precision highp float;
uniform vec3 iResolution;
uniform vec4 iMouse;
uniform float iTime;
uniform int iFrame;
uniform float hue;
uniform float level;
uniform float speed;
uniform bool blackout;

out vec4 fragColor;

void mainImage(out vec4 fragColor, in vec2 fragCoord);

void main() {
    mainImage(fragColor, gl_FragCoord.xy);
}
"""

# Se usa solo si no hay ningun shader valido al arrancar: nunca deja el deck en negro.
_RESPALDO_MAIN = """
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = 0.5 + 0.5 * cos(iTime * 0.5 + uv.xyx * 3.0 + vec3(0.0, 2.0, 4.0) + hue * 6.28318);
    fragColor = vec4(c * 0.25, 1.0);
}
"""

_BLIT_FS = """#version 300 es
precision highp float;
uniform highp sampler2D tex;
uniform float alfa;
out vec4 fragColor;
void main() {
    fragColor = vec4(texelFetch(tex, ivec2(gl_FragCoord.xy), 0).rgb, alfa);
}
"""

_NO_UNIFORMES = frozenset(("shader", "text", "blackout", "hue", "speed", "level",
                           "_sceneCutShader", "sceneRevision", *POST_KEYS))

# Gancho de decks_texture (tarea 2.2: iChannel0..3 y buffers multipaso): fabrica(neon, ident,
# fuente) -> None (el shader no usa canales: camino de siempre) | (plan, programa de la pasada
# final). Es None si decks_texture no se cargo; entonces los shaders con canales no compilan.
FABRICA_CANALES = None


class Neon(DeckSource):
    """Ejecuta el shader Shadertoy `params["shader"]` con los mismos uniformes que antes
    (iResolution, iMouse, iTime, iFrame, hue, level, speed, blackout y los PARAMS numericos/
    booleanos que el shader declare).

    Cambio de shader sin salto:
      * el programa nuevo se compila y enlaza ANTES de descartar el viejo; mientras tanto se
        sigue dibujando el viejo (no hay fotograma negro);
      * si falla, se conserva el viejo, el error queda en estado()["error"] y no se reintenta
        hasta que se pida otro shader;
      * al cambiar bien, la ultima imagen del shader viejo se congela y se funde sobre el
        nuevo durante DURACION_FUNDIDO s (una pasada barata, sin ejecutar dos shaders a la vez).
    La compilacion ocurre en el mismo hilo de render (un solo contexto GL): un shader muy
    pesado puede costar un fotograma largo al enlazar, pero nunca uno negro.
    """

    es_marcador = False
    DURACION_FUNDIDO = 0.3

    def __init__(self):
        self.gl = None
        self._prog = None
        self._locs = {}
        self._id = None            # id del shader realmente en pantalla
        self._pedido = None
        self._fallido = None       # ultimo id que no compilo (no se reintenta)
        self._error = None
        self._previo = None        # textura con el ultimo fotograma del shader anterior
        self._fundido_t0 = None
        self._blit = None
        self._ultimo_fbo = None
        self._ultimo_n = -10
        self._plan = None          # pasadas/canales del shader actual (decks_texture) o None

    # --- carga ---
    def _cargar(self, ident):
        """Fuente GLSL del id: shaders/<id>.glsl y, si no esta, <raiz>/<id>.glsl (p. ej. neon)."""
        try:
            return catalog.load_source(SHADERS_DIR, ident)
        except FileNotFoundError:
            return catalog.load_source(RAIZ_DIR, ident)

    def _construir(self, fuente):
        return compilar_programa(self.gl, VERTICE_PANTALLA, _PREAMBULO_SHADERTOY + fuente + "\n")

    def _plan_nuevo(self, ident, fuente):
        """(plan o None, programa final). Con canales/pasadas lo construye decks_texture."""
        if FABRICA_CANALES is not None:
            hecho = FABRICA_CANALES(self, ident, fuente)
            if hecho is not None:
                return hecho
        return None, self._construir(fuente)

    # --- ciclo de vida ---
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
            if info["canales"].get("aviso"):          # p. ej. video sin decodificador: visible, no es un error
                info["aviso"] = info["canales"]["aviso"]
        return info

    # --- cambio de shader ---
    def _cambiar(self, ident, ctx):
        gl = self.gl
        try:
            plan, nuevo = self._plan_nuevo(ident, self._cargar(ident))
        except Exception as e:
            self._fallido = ident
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
        if self._prog is None and self._fallido is None:
            self._cambiar(pedido, ctx)
        elif pedido == self._id:
            self._error = None
            self._fallido = None
        elif pedido != self._fallido:
            self._cambiar(pedido, ctx)
        if self._prog is None:
            self._arrancar_con_respaldo()

        plan = self._plan
        if plan is not None:
            plan.pasadas(ctx, self)          # buffers A..D; deja FBO y viewport como estaban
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
        """Uniformes de siempre del programa en uso; `loc(nombre)` da la localizacion en el
        programa activo y `frame` sustituye a ctx.frame (pasadas con canales)."""
        gl = self.gl
        params = ctx.params
        gl.glUniform3f(loc("iResolution"), float(ctx.ancho), float(ctx.alto), 1.0)
        gl.glUniform1f(loc("iTime"), ctx.tiempo)
        gl.glUniform1i(loc("iFrame"), int(ctx.frame if frame is None else frame))
        gl.glUniform1f(loc("hue"), ctx.hue)
        gl.glUniform1f(loc("level"), ctx.level)
        gl.glUniform1f(loc("speed"), ctx.speed)
        gl.glUniform1i(loc("blackout"), 1 if params.get("blackout") else 0)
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
            # cadenas/enums se ignoran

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

_GRID_FS = """#version 300 es
precision highp float;
uniform vec3 iResolution;
uniform float iTime;
uniform float hue;
uniform float level;
uniform float speed;
out vec4 fragColor;

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

vec3 paleta(float h) {
    return 0.5 + 0.5 * cos(6.28318 * (h + vec3(0.0, 0.33, 0.67)));
}

// Cobertura antialias de la linea mas cercana en cada eje (d = distancia a la linea en celdas).
vec2 lineas(vec2 p, float ancho) {
    vec2 d = 0.5 - abs(fract(p) - 0.5);
    vec2 aa = fwidth(p) * 1.5 + 1e-4;
    vec2 g = 1.0 - smoothstep(vec2(ancho), vec2(ancho) + aa, d);
    return g * clamp(1.0 - aa * 0.6, 0.0, 1.0);   // lejos, donde la celda < pixel, se apaga (sin moire)
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * iResolution.xy) / iResolution.y;
    float t = iTime;
    float nivel = clamp(level, 0.0, 1.0);

    vec3 suelo = paleta(hue);
    vec3 techo = paleta(hue + 0.3);
    vec3 col = vec3(0.0);

    // Pasillo: suelo y techo simetricos respecto al horizonte (y = 0), z = profundidad.
    float h = abs(uv.y) + 0.012;
    float z = 0.32 / h;
    vec2 p = vec2(uv.x * z * 1.6, z + t * 1.5);
    vec3 tinte = uv.y < 0.0 ? suelo : techo;

    vec2 l = lineas(p, 0.025 + 0.03 * nivel);
    float linea = max(l.x, l.y);
    float bruma = exp(-z * 0.075);

    // Celdas que destellan al azar, mas vivas con la velocidad.
    vec2 celda = floor(p);
    float r = hash(celda);
    float destello = step(0.72, r) * (0.5 + 0.5 * sin(t * (1.0 + 2.0 * r) * 1.5 + r * 40.0));
    vec3 relleno = tinte.zxy * destello * 0.45;

    col += (tinte * linea * 1.4 + relleno) * bruma;

    // Resplandor del horizonte y del punto de fuga.
    float horizonte = exp(-abs(uv.y) * 16.0);
    col += mix(suelo, techo, 0.5) * horizonte * (0.35 + 0.35 * nivel);
    col += suelo * exp(-length(uv * vec2(1.0, 1.8)) * 6.0) * 0.5;

    // Pulso suave con el tiempo (iTime ya va escalado por speed).
    col *= 0.85 + 0.15 * sin(t * 2.0);

    col *= 0.3 + 1.0 * nivel;
    col = 1.0 - exp(-col * 1.4);                 // compresion suave de brillos
    col *= 1.0 - 0.45 * dot(uv, uv);             // viñeta
    fragColor = vec4(col, 1.0);
}
"""


class _ProgramaSimple(DeckSource):
    """Base para fuentes de un solo fragment shader con los uniformes basicos."""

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
    """Rejilla en perspectiva (suelo y techo) con destellos: reacciona a hue (color),
    level (brillo y grosor de linea) y speed (via iTime, la velocidad de avance)."""

    FS = _GRID_FS


# ---------------------------------------------------------------------------
# Marcadores: texture / object / live aun sin implementacion
# ---------------------------------------------------------------------------

_MARCADOR_FS = """#version 300 es
precision highp float;
uniform vec3 iResolution;
uniform float iTime;
uniform float hue;
uniform float level;
uniform float speed;
out vec4 fragColor;
void main() {
    // Rayas diagonales ambar muy tenues sobre negro: avisa de que el deck no tiene fuente real
    // sin molestar en pantalla.
    float d = (gl_FragCoord.x + gl_FragCoord.y) / 36.0;
    float raya = smoothstep(0.45, 0.55, abs(fract(d) - 0.5) * 2.0);
    fragColor = vec4(vec3(1.0, 0.62, 0.08) * (1.0 - raya) * 0.07, 1.0);
}
"""


class Marcador(_ProgramaSimple):
    """Sustituto discreto de una fuente que no existe (aun) o que fallo al iniciar."""

    es_marcador = True
    FS = _MARCADOR_FS


def _clase_marcador(nombre):
    return type("Marcador_" + nombre, (Marcador,), {"nombre": nombre})


register("neon", Neon)
register("grid", Grid)
for _nombre in ("texture", "object", "live"):
    register(_nombre, _clase_marcador(_nombre))
del _nombre

# ---------------------------------------------------------------------------
# Mezcla de A y B
# ---------------------------------------------------------------------------

BLEND_INDICES = {"normal": 0, "add": 1, "screen": 2, "multiply": 3}

# Fragmento GLSL que renderer.py incrusta en la pasada de salida. deckModo: 0 solo A, 1 solo B,
# 2 mezcla de A y B, 3 nada (negro). Mismo calculo que componer_referencia().
GLSL_COMPOSICION = """
uniform highp sampler2D deckA;
uniform highp sampler2D deckB;
uniform float deckMix;
uniform int deckBlend;
uniform int deckModo;

vec3 componer(vec2 uv) {
    if (deckModo == 0) return texture(deckA, uv).rgb;
    if (deckModo == 1) return texture(deckB, uv).rgb;
    if (deckModo != 2) return vec3(0.0);
    vec3 a = texture(deckA, uv).rgb;
    vec3 b = texture(deckB, uv).rgb;
    vec3 base = mix(a, b, deckMix);
    vec3 op = base;
    if (deckBlend == 1) op = a + b;
    else if (deckBlend == 2) op = 1.0 - (1.0 - a) * (1.0 - b);
    else if (deckBlend == 3) op = a * b;
    float w = 1.0 - abs(2.0 * deckMix - 1.0);
    return mix(base, op, w);
}
"""


def componer_referencia(a, b, mix, blend="normal"):
    """Misma formula que GLSL_COMPOSICION; a y b pueden ser floats o arrays de numpy."""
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
    """Que muestrea la pasada de salida: modo ("A", "B", "AB"), texturas y parametros."""

    def __init__(self, modo, tex_a, tex_b, mix, blend):
        self.modo = modo
        self.tex_a = tex_a
        self.tex_b = tex_b
        self.mix = mix
        self.blend = blend            # indice de BLEND_INDICES

    def __repr__(self):
        return "Resultado(%s, a=%s, b=%s, mix=%.3f, blend=%d)" % (
            self.modo, self.tex_a, self.tex_b, self.mix, self.blend)


# ---------------------------------------------------------------------------
# Gestor de decks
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
    """Dos decks (A y B) con su FBO, sus fuentes y la decision de que dibujar cada fotograma."""

    EPS = 1e-3          # |mix| por debajo/encima de esto se trata como 0/1 (no se dibuja el otro)

    def __init__(self, gl, ancho, alto, registro=None, msaa=None):
        self.msaa = msaa
        self.gl = gl
        self.ancho = int(ancho)
        self.alto = int(alto)
        self.registro = SOURCES if registro is None else registro
        self._ent = {}              # nombre de fuente -> _Entrada (instancia compartida)
        self._fbos = {}             # "A"/"B" -> (fbo, textura)
        self._ctx = Contexto(gl, self.ancho, self.alto)
        self._n = 0
        self._pedidas = {}
        self._renderiza = {"A": False, "B": False}
        self._mix = 0.0
        self._blend = "normal"
        self._modo = "A"

    # --- instancias ---
    def _entrada(self, nombre):
        ent = self._ent.get(nombre)
        if ent is not None:
            return ent
        clase = self.registro.get(nombre)
        inst, error = None, None
        if clase is None:
            error = "fuente desconocida: %s" % nombre
        else:
            try:
                inst = clase()
                if self.msaa is not None and hasattr(inst, "muestras_solicitadas"):
                    inst.muestras_solicitadas = self.msaa
                inst.init(self.gl, self.ancho, self.alto)
            except Exception as e:
                error = "init de %s: %s" % (nombre, e)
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

    # --- fotograma ---
    def renderizar(self, params, tiempo, ahora, frame, vao=None):
        """Dibuja los decks necesarios y devuelve un Resultado. Restaura FBO y viewport."""
        gl = self.gl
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
        if modo == "AB" and nombre_a == nombre_b and idx == 0:
            modo = "A"          # el fundido de una imagen consigo misma es esa imagen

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
            msg = "render de %s: %s" % (nombre, e)
            ent.error = msg
            if ent.log != msg:
                ent.log = msg
                _log(msg)
                traceback.print_exc()
            return tex          # conserva la ultima imagen del FBO (nada de negro ni caida)
        if ent.error and ent.error.startswith("render de "):
            ent.error = None
            ent.log = None
        if res is None or isinstance(res, bool):
            return tex
        try:
            return int(res)
        except (TypeError, ValueError):
            return tex

    # --- estado para /api/state ---
    def estado(self):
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

    def liberar(self):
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
# Fuentes opcionales de otros modulos (una linea por modulo nuevo)
# ---------------------------------------------------------------------------

FUENTES_OPCIONALES = ["decks_texture", "decks_object", "decks_text"]


def cargar_opcionales(modulos=None):
    """Importa los modulos de fuentes; si no existen se ignoran, si fallan se registra el error."""
    cargados = []
    for nombre in (FUENTES_OPCIONALES if modulos is None else modulos):
        try:
            importlib.import_module(nombre)
            cargados.append(nombre)
        except ImportError as e:
            if getattr(e, "name", None) != nombre:     # falta una dependencia DENTRO del modulo
                _log("fuente opcional %s no cargada: %s" % (nombre, e))
        except Exception as e:
            _log("fuente opcional %s fallo al importar: %s" % (nombre, e))
            traceback.print_exc()
    return cargados


cargar_opcionales()
