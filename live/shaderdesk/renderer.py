import os
import signal
import threading
import traceback
from ctypes import byref
from pathlib import Path
from types import SimpleNamespace

from shaderbang import lib as sb
from shaderbang.input import Input

import decks
import proyeccion

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")

# Pasada final de salida: muestrea los decks A y B ya renderizados en sus FBO, los mezcla
# (decks.GLSL_COMPOSICION) y aplica sobre ese resultado recorte, solape, esquinas, region,
# titulo, gamma/brillo y carta de ajuste, exactamente como antes se aplicaban sobre mainImage.
_SALIDA_CABECERA = """#version 300 es
precision highp float;
uniform vec3 iResolution;
uniform bool blackout;
uniform sampler2D titleTex;
uniform vec2 titleUvMin;
uniform vec2 titleUvMax;

uniform vec4 outRegion;
uniform vec4 outCrop;
uniform vec4 outBlend;
uniform float outBlendGamma;
uniform float outBlendPower;
uniform float outGamma;
uniform float outBrightness;
uniform vec3 outHx;                               // homografia INVERSA (pantalla -> contenido), por filas
uniform vec3 outHy;
uniform vec3 outHw;
uniform bool outTestPattern;
"""

# Malla de deformacion (solo en la variante #define WARP): superficie bicubica Catmull-Rom sobre una
# rejilla de hasta 9x9 nodos que guardan su desplazamiento. Se invierte con iteracion de punto fijo.
# Debe coincidir con proyeccion.warp_desplazamiento / warp_inverso (las pruebas lo comparan).
_SALIDA_WARP = """
uniform vec2 outWarp[81];                         // desplazamiento de cada nodo, fila-mayor
uniform ivec2 outWarpN;                           // columnas, filas

vec2 warpNodo(int i, int j) {
    return outWarp[clamp(j, 0, outWarpN.y - 1) * outWarpN.x + clamp(i, 0, outWarpN.x - 1)];
}

vec2 warpCR(vec2 p0, vec2 p1, vec2 p2, vec2 p3, float t) {
    return 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t * t
                  + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t * t * t);
}

vec2 warpDesp(vec2 p) {
    vec2 q = clamp(p, 0.0, 1.0) * vec2(outWarpN - 1);
    ivec2 i0 = min(ivec2(q), outWarpN - 2);
    vec2 t = q - vec2(i0);
    vec2 f[4];
    for (int k = 0; k < 4; k++) {
        int j = i0.y + k - 1;
        f[k] = warpCR(warpNodo(i0.x - 1, j), warpNodo(i0.x, j),
                      warpNodo(i0.x + 1, j), warpNodo(i0.x + 2, j), t.x);
    }
    return warpCR(f[0], f[1], f[2], f[3], t.y);
}

vec2 warpInverso(vec2 s) {
    vec2 u = s;
    for (int k = 0; k < WARP_ITER; k++) u = s - warpDesp(u);
    return u;
}
"""

_SALIDA_CUERPO = decks.GLSL_COMPOSICION + """
out vec4 fragColor;

void main() {
    vec2 uv = gl_FragCoord.xy / iResolution.xy;       // GL: y hacia arriba
    vec2 su = vec2(uv.x, 1.0 - uv.y);                 // pantalla del proyector: y hacia abajo (como la UI)

    // Recorte: los margenes (l,r,t,b) quedan negros y el contenido ocupa el resto.
    vec2 csize = max(vec2(1.0 - outCrop.x - outCrop.y, 1.0 - outCrop.z - outCrop.w), vec2(0.01));
    vec2 cuv = (su - outCrop.xz) / csize;
    if (cuv.x < 0.0 || cuv.x > 1.0 || cuv.y < 0.0 || cuv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Geometria, de pantalla a contenido: primero la malla (ajuste fino sobre la pared), luego la
    // homografia exacta de las 4 esquinas + keystone (outH* ya es la inversa; identidad = sin efecto).
    vec2 guia = cuv;
#ifdef WARP
    guia = warpInverso(cuv);
#endif
    vec3 hp = vec3(dot(outHx, vec3(guia, 1.0)), dot(outHy, vec3(guia, 1.0)), dot(outHw, vec3(guia, 1.0)));
    if (hp.z <= 1e-4) {                               // al otro lado de la linea de fuga: fuera de la imagen
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec2 wuv = hp.xy / hp.z;
    if (wuv.x < 0.0 || wuv.x > 1.0 || wuv.y < 0.0 || wuv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Mascara de solape: smoothstep por borde (l,r,t,b), elevada a blendPower y corregida con 1/blendGamma.
    // Se calcula sobre la coordenada de CONTENIDO (ya corregida la geometria): la rampa sigue a los bordes
    // de la imagen en la pared y la suma de dos proyectores sigue valiendo 1 aunque haya esquinas o malla.
    float mask = 1.0;
    if (outBlend.x > 0.0) mask *= pow(smoothstep(0.0, outBlend.x, wuv.x), outBlendPower);
    if (outBlend.y > 0.0) mask *= pow(smoothstep(0.0, outBlend.y, 1.0 - wuv.x), outBlendPower);
    if (outBlend.z > 0.0) mask *= pow(smoothstep(0.0, outBlend.z, wuv.y), outBlendPower);
    if (outBlend.w > 0.0) mask *= pow(smoothstep(0.0, outBlend.w, 1.0 - wuv.y), outBlendPower);
    mask = pow(mask, 1.0 / outBlendGamma);

    // Region = porcion del lienzo virtual que cubre este proyector (la UI la dibuja sobre el lienzo).
    vec2 puv = outRegion.xy + wuv * outRegion.zw;     // coordenada de lienzo, y hacia abajo
    vec2 guv = vec2(puv.x, 1.0 - puv.y);              // coordenada GL para los decks / titulo

    vec4 color = vec4(0.0, 0.0, 0.0, 1.0);
    if (!blackout) {
        color.rgb = componer(guv);                    // mezcla de los decks A y B

        // Titulo.
        vec2 tuv = (guv - titleUvMin) / (titleUvMax - titleUvMin);
        if (tuv.x >= 0.0 && tuv.x <= 1.0 && tuv.y >= 0.0 && tuv.y <= 1.0) {
            float a = texture(titleTex, tuv).r;
            color.rgb = mix(color.rgb, vec3(1.0), a);
        }
    }

    // Gamma / brillo.
    color.rgb = pow(max(color.rgb, 0.0), vec3(outGamma)) * outBrightness;

    // Mascara de solape.
    color.rgb *= mask;

    // Test pattern overlay.
    if (outTestPattern && !blackout) {
        vec2 tp = wuv;                                // la carta sigue la geometria: en la pared se ve la rejilla corregida
        // Grid lines.
        float gx = abs(fract(tp.x * 8.0) - 0.5);
        float gy = abs(fract(tp.y * 8.0) - 0.5);
        float grid = smoothstep(0.45, 0.5, max(gx, gy));
        // Circles.
        float d = length(tp - vec2(0.5, 0.5));
        float circle = smoothstep(0.28, 0.30, d) * (1.0 - smoothstep(0.30, 0.32, d));
        // Color bars.
        float bar = step(0.5, fract(tp.x * 6.0));
        vec3 bars = vec3(bar, 1.0 - bar, 0.5);
        // Border marks.
        float border = 0.0;
        if (tp.x < 0.02 || tp.x > 0.98 || tp.y < 0.02 || tp.y > 0.98) {
            border = 1.0;
        }
        vec3 tpColor = vec3(grid) + vec3(circle) + bars * 0.3 + vec3(border) * 0.5;
        color.rgb = mix(color.rgb, tpColor, 0.5);
    }

    fragColor = color;
}
"""


def fragmento_salida(warp: bool = False) -> str:
    """Fuente GLSL de la pasada de salida. Con warp=True incluye la malla de deformacion; sin ella el
    shader no paga nada por la malla (los proyectores sin malla activa usan la variante simple)."""
    if not warp:
        return _SALIDA_CABECERA + _SALIDA_CUERPO
    cab = _SALIDA_CABECERA.replace("precision highp float;\n",
                                   "precision highp float;\n#define WARP\n#define WARP_ITER %d\n"
                                   % proyeccion.WARP_ITERACIONES, 1)
    return cab + _SALIDA_WARP + _SALIDA_CUERPO


FRAGMENTO_SALIDA = fragmento_salida(False)
FRAGMENTO_SALIDA_WARP = fragmento_salida(True)


class Renderer(Input):

    def __init__(self, name: str, store, shader: Path, device: Path | None = None,
                 connector: int | None = None, mode: tuple[int, int] = (1280, 720),
                 refresh: int = 60, frames: int = 0, output_index: int = 0):
        super().__init__(name)
        self.store = store
        self.shader = Path(shader)
        self.device = Path(device) if device is not None else None
        self.connector = connector
        self.mode = mode
        self.refresh = refresh
        self.frames = frames
        self.output_index = output_index

        self._gl = None
        self._program = None
        self._vao = None
        self._text_texture = None
        self._text_tex_id = None
        self._text_last = None
        self._text_size = (512, 32)
        self._time = 0.0
        self._frame = 0
        self._width = mode[0]
        self._height = mode[1]
        self._initialized = False
        self._error = None
        self._uniform_cache = {}
        self._variantes = {}            # {warp: (programa, cache de uniforms, ultima malla subida)}
        self._decks = None
        self._estado_decks = None
        self._preview = getattr(store, "preview", None)
        self._preview_capture = None

    def _ensure_gl(self):
        if self._gl is not None:
            return self._gl
        os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
        import OpenGL
        OpenGL.ERROR_CHECKING = True
        from OpenGL import GL
        try:
            version = GL.glGetString(GL.GL_VERSION)
        except Exception as exc:
            raise RuntimeError("El renderizador necesita un contexto OpenGL activo") from exc
        if not version:
            raise RuntimeError("El renderizador necesita un contexto OpenGL activo")
        version = version.decode("utf-8", "replace") if isinstance(version, bytes) else str(version)
        if "OpenGL ES" in version:
            from OpenGL import GLES3 as gl
        else:
            gl = GL
        self._gl = gl
        return gl

    def _build_program(self, warp: bool = False):
        """Programa de la pasada de salida. La variante con malla de deformacion se compila solo
        la primera vez que un proyector la necesita (el shader Shadertoy vive en `neon`, decks.py)."""
        return decks.compilar_programa(self._gl, decks.VERTICE_PANTALLA, fragmento_salida(warp))

    def _usar_variante(self, warp: bool):
        """Deja como programa activo la variante simple o la de malla (compilandola si hace falta)."""
        if warp not in self._variantes:
            self._variantes[warp] = [self._build_program(warp), {}, None]
        self._program, self._uniform_cache, _ = self._variantes[warp]

    def _build_text_texture(self):
        GL = self._gl
        tex = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R8, self._text_size[0], self._text_size[1],
                        0, GL.GL_RED, GL.GL_UNSIGNED_BYTE, None)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        return tex

    def _render_text(self, text: str):
        from PIL import Image, ImageDraw, ImageFont
        width, height = self._text_size
        img = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
        safe = text
        try:
            safe.encode("utf-8")
        except Exception:
            safe = text.encode("latin1", "replace").decode("latin1")
        if font is not None:
            draw.text((4, 4), safe, fill=255, font=font)
        else:
            draw.text((4, 4), safe, fill=255)
        data = img.transpose(Image.FLIP_TOP_BOTTOM).tobytes()
        GL = self._gl
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._text_tex_id)
        GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, width, height,
                           GL.GL_RED, GL.GL_UNSIGNED_BYTE, data)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)

    def _loc(self, name: str):
        if name in self._uniform_cache:
            return self._uniform_cache[name]
        GL = self._gl
        loc = GL.glGetUniformLocation(self._program, name)
        self._uniform_cache[name] = loc
        return loc

    def init(self, width, height):
        self._width = width
        self._height = height
        GL = self._ensure_gl()
        self._variantes = {}
        self._usar_variante(False)
        self._vao = GL.glGenVertexArrays(1)
        GL.glBindVertexArray(self._vao)
        self._text_tex_id = self._build_text_texture()
        # Los decks crean sus FBO y sus fuentes de forma perezosa (la primera vez que se ven).
        self._decks = decks.Decks(GL, width, height)
        self._initialized = True

    def _publicar_estado(self):
        """Pasa al Store el estado real de los decks (/api/state) solo cuando cambia."""
        info = self._decks.estado()
        if info == self._estado_decks:
            return
        self._estado_decks = info
        try:
            self.store.set_render_status(info)
        except AttributeError:
            pass        # un Store sin ese metodo (pruebas, herramientas) no impide dibujar

    def _subir_geometria(self, corners, keystone, warp, con_warp):
        """Homografia inversa (esquinas + keystone) y, si esta activa, la malla de deformacion."""
        GL = self._gl
        h = proyeccion.homografia_inversa(corners or [[0.0, 0.0]] * 4, keystone)
        for nombre, fila in zip(("outHx", "outHy", "outHw"), h):
            GL.glUniform3f(self._loc(nombre), float(fila[0]), float(fila[1]), float(fila[2]))
        if con_warp:
            variante = self._variantes[True]
            plano = proyeccion.aplanar_warp(warp)
            clave = (warp["cols"], warp["rows"], tuple(plano))
            if variante[2] != clave:                  # los uniforms persisten: solo se suben si cambian
                GL.glUniform2i(self._loc("outWarpN"), int(warp["cols"]), int(warp["rows"]))
                GL.glUniform2fv(self._loc("outWarp"), proyeccion.WARP_MAX * proyeccion.WARP_MAX, plano)
                variante[2] = clave

    def render(self, frame, time):
        if not self._initialized:
            return
        GL = self._gl
        snapshot = self.store.snapshot()
        hue = float(snapshot.get("hue", 0.0))
        speed = float(snapshot.get("speed", 0.0))
        level = float(snapshot.get("level", 0.0))
        text = str(snapshot.get("text", ""))[:64]
        # El deck "text" ya dibuja ese mismo parametro en 3D: sin el titulo plano duplicado en la esquina.
        if "text" in (snapshot.get("deckA"), snapshot.get("deckB")):
            text = ""
        blackout = bool(snapshot.get("blackout", False))

        last = getattr(self, "_last_seconds", time)
        self._time += speed * (time - last)
        self._last_seconds = time
        self._frame = int(frame)

        if text != self._text_last:
            self._render_text(text)
            self._text_last = text

        GL.glBindVertexArray(self._vao)

        # Decks: cada uno dibuja su fuente en su FBO (solo los que se ven segun `mix`).
        # En blackout no se evalua ninguna fuente (como antes con mainImage).
        if blackout:
            resultado = decks.Resultado("A", 0, 0, 0.0, 0)
            modo = 3
        else:
            resultado = self._decks.renderizar(snapshot, self._time, time, self._frame, self._vao)
            self._publicar_estado()
            modo = {"A": 0, "B": 1, "AB": 2}[resultado.modo]

        # Salida elegida (la de este proyector) y variante del shader: con malla de deformacion activa
        # se usa la variante #define WARP; si no, la simple, sin coste.
        outputs = snapshot.get("outputs") or []
        out = None
        if outputs:
            idx = self.output_index
            if idx < 0 or idx >= len(outputs):
                idx = 0
            out = outputs[idx]
        warp = out.get("warp") if out else None
        con_warp = proyeccion.warp_activo(warp)
        self._usar_variante(con_warp)

        GL.glUseProgram(self._program)
        GL.glBindVertexArray(self._vao)

        GL.glUniform3f(self._loc("iResolution"),
                       float(self._width), float(self._height), 1.0)
        GL.glUniform1i(self._loc("blackout"), 1 if blackout else 0)

        # Output uniforms.
        if out:
            region = out["region"]
            crop = out["crop"]
            blend = out["blend"]
            corners = out["corners"]

            GL.glUniform4f(self._loc("outRegion"),
                           float(region["x"]), float(region["y"]),
                           float(region["w"]), float(region["h"]))
            GL.glUniform4f(self._loc("outCrop"),
                           float(crop["l"]), float(crop["r"]),
                           float(crop["t"]), float(crop["b"]))
            GL.glUniform4f(self._loc("outBlend"),
                           float(blend["l"]), float(blend["r"]),
                           float(blend["t"]), float(blend["b"]))
            GL.glUniform1f(self._loc("outBlendGamma"), float(out["blendGamma"]))
            GL.glUniform1f(self._loc("outBlendPower"), float(out["blendPower"]))
            GL.glUniform1f(self._loc("outGamma"), float(out["gamma"]))
            GL.glUniform1f(self._loc("outBrightness"), float(out["brightness"]))
            self._subir_geometria(corners, float(snapshot.get("keystone", 0.0)), warp, con_warp)
            GL.glUniform1i(self._loc("outTestPattern"), 1 if out["testPattern"] else 0)
        else:
            GL.glUniform4f(self._loc("outRegion"), 0.0, 0.0, 1.0, 1.0)
            for name in ("outBlendGamma", "outBlendPower", "outGamma", "outBrightness"):
                GL.glUniform1f(self._loc(name), 1.0)
            self._subir_geometria(None, 0.0, None, False)

        # Mezcla de decks: unidad 1 = deck A, unidad 2 = deck B (en modo A o B se enlaza la
        # misma textura en las dos); unidad 0 = titulo.
        GL.glActiveTexture(GL.GL_TEXTURE1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, resultado.tex_a)
        GL.glActiveTexture(GL.GL_TEXTURE2)
        GL.glBindTexture(GL.GL_TEXTURE_2D, resultado.tex_b)
        GL.glUniform1i(self._loc("deckA"), 1)
        GL.glUniform1i(self._loc("deckB"), 2)
        GL.glUniform1f(self._loc("deckMix"), float(resultado.mix))
        GL.glUniform1i(self._loc("deckBlend"), int(resultado.blend))
        GL.glUniform1i(self._loc("deckModo"), modo)

        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._text_tex_id)
        GL.glUniform1i(self._loc("titleTex"), 0)
        tex_w, tex_h = self._text_size
        margin = 0.05 * self._width
        tex_w_prop = min(tex_w, 0.85 * self._width - margin)
        tex_h_prop = tex_w_prop * tex_h / tex_w
        uv_min_x = margin / self._width
        uv_max_x = uv_min_x + tex_w_prop / self._width
        uv_min_y = 0.0
        uv_max_y = tex_h_prop / self._height
        GL.glUniform2f(self._loc("titleUvMin"), uv_min_x, uv_min_y)
        GL.glUniform2f(self._loc("titleUvMax"), uv_max_x, uv_max_y)

        GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

        if self._preview is not None and self._preview.enabled:
            self._preview.capture(frame, self._read_preview)

    def _read_preview(self):
        if self._preview_capture is None:
            from preview_gl import PreviewCapture
            self._preview_capture = PreviewCapture(self._gl)
        return self._preview_capture.read(self._width, self._height)


def run(store, args):
    from shaderbang import options
    from types import SimpleNamespace
    from pathlib import Path
    from ctypes import byref
    import threading
    import signal

    observer = Renderer(
        "shaderbang",
        store,
        Path(args.shader),
        refresh=args.refresh or 60,
        output_index=getattr(args, "output", 0),
    )

    opt = options(
        SimpleNamespace(
            device=Path(args.device) if args.device else None,
            mode=args.mode,
            connector=args.connector,
            refresh=args.refresh,
            frames=args.frames,
            async_page_flip=False,
            atomic_drm_mode=False,
        )
    )

    if sb.init(byref(opt)) != 0:
        raise RuntimeError("shaderbang init failed")

    if sb.run() != 0:
        raise RuntimeError("shaderbang run failed")

    thread = threading.Thread(target=sb.join, daemon=True)
    thread.start()

    def _handle_term(signum, frame):
        sb.stop()
        thread.join()

    signal.signal(signal.SIGTERM, _handle_term)

    try:
        while thread.is_alive():
            thread.join(0.2)
    except KeyboardInterrupt:
        sb.stop()
        thread.join()
    except Exception:
        sb.stop()
        thread.join()
        raise
