"""Pasada de salida, rótulo 2D y variantes de posproceso."""


import math

import decks
import proyeccion
from effects import active as active_effects
from projection_zones import MAX_POINTS, ZONE_MODES, zone_geometry
from zone_shaders import zone_shader_key
from zone_media import ACT_GLSL, ZoneMedia
from zone_outline import DEFAULT_OUTLINE, OUTLINE_GLSL, outline_arc, outline_reach, upload_outline

# Pasada final de salida: muestrea los decks A y B ya renderizados en sus FBO, los mezcla
# (decks.GLSL_COMPOSICION) y aplica sobre ese resultado recorte, geometria (malla + homografia),
# solape, region, titulo, gamma/brillo y carta de ajuste.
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
uniform vec3 outGammaRGB;
uniform float outBrightness;
uniform vec3 outBlackLevel;
uniform int outCalibrationPattern; // 0=off, 1=black, 2=gray, 3=rgb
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

# Variante con la inversa de la malla ya horneada (warplut_*.py): una sola lectura bilineal por pixel.
# El texel i de la LUT cae en x = i/(N-1); la LUT guarda el desplazamiento respecto a la identidad.
_SALIDA_WARP_LUT = """
uniform highp sampler2D outWarpLut;

vec2 warpInverso(vec2 s) {
    vec2 n = vec2(WARP_LUT_W, WARP_LUT_H);
    return s + texture(outWarpLut, s * ((n - 1.0) / n) + 0.5 / n).rg;
}
"""

_SALIDA_ZONAS = "#define ZONES\n" + "".join(
    f"#define ZONE_{mode.upper()} {index}\n" for index, mode in enumerate(ZONE_MODES)
) + """
uniform int zoneMode;
uniform sampler2D zoneTex;
uniform vec3 zoneColor;
uniform vec3 zoneColor2;
uniform vec4 zoneSource;
uniform float zonePulse;
uniform float zoneLevel;
uniform int zonePointCount;
#define ZONE_POINTS_MAX %d
uniform vec2 zonePoints[ZONE_POINTS_MAX];

bool insideZone(vec2 p) {
    bool inside = false;
    vec2 a = zonePoints[zonePointCount - 1];
    for (int i = 0; i < zonePointCount; i++) {
        vec2 b = zonePoints[i];
        if ((a.y > p.y) != (b.y > p.y)) {
            float x = a.x + (b.x - a.x) * (p.y - a.y) / (b.y - a.y);
            if (p.x < x) inside = !inside;
        }
        a = b;
    }
    return inside;
}
""" % MAX_POINTS + OUTLINE_GLSL + ACT_GLSL

_SALIDA_CUERPO = decks.GLSL_COMPOSICION + """
out vec4 fragColor;

vec3 calibrarColor(vec3 rgb, vec2 wuv, float mask) {
    rgb = pow(max(rgb, 0.0), outGammaRGB);
    if (any(greaterThan(outBlackLevel, vec3(0.0)))) {
        vec4 distancia = vec4(wuv.x, 1.0 - wuv.x, wuv.y, 1.0 - wuv.y);
        // El negro digital sube solo donde no se suma la luz de otro proyector.
        if (all(greaterThanEqual(distancia, outBlend))) {
            rgb = mix(rgb, vec3(1.0), outBlackLevel);
        }
    }
    return rgb * outBrightness * mask;
}

void main() {
    vec2 uv = gl_FragCoord.xy / iResolution.xy;       // GL: y hacia arriba
    vec2 su = vec2(uv.x, 1.0 - uv.y);                 // pantalla del proyector: y hacia abajo (como la UI)

    // Recorte: los margenes (l,r,t,b) quedan negros y el contenido ocupa el resto.
    vec2 csize = vec2(1.0 - outCrop.x - outCrop.y, 1.0 - outCrop.z - outCrop.w);
    if (csize.x <= 0.0 || csize.y <= 0.0) {
#ifdef ZONES
        discard;
#endif
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec2 cuv = (su - outCrop.xz) / csize;
    if (cuv.x < 0.0 || cuv.x > 1.0 || cuv.y < 0.0 || cuv.y > 1.0) {
#ifdef ZONES
        discard;
#endif
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Geometria, de pantalla a contenido: primero la malla (ajuste fino sobre la pared), luego la
    // homografia exacta de las 4 esquinas + keystone (outH* ya es la inversa; identidad = sin efecto).
#ifdef ZONES
    bool inside = insideZone(su);
    bool hasOutline = zoneMode == ZONE_OUTLINE || act.mode == ACT_OUTLINE;
#ifdef ACT_CROSSFADE
    hasOutline = hasOutline || (previousActWeight > 0.0 && previousAct.mode == ACT_OUTLINE);
#endif
    if (!inside && (!hasOutline || zoneMode == ZONE_MASK || outTestPattern || outCalibrationPattern != 0)) discard;
    if (zoneMode == ZONE_MASK) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec2 guia = su;
#else
    vec2 guia = cuv;
#endif
#ifdef WARP
    guia = warpInverso(cuv);
#endif
    vec3 hp = vec3(dot(outHx, vec3(guia, 1.0)), dot(outHy, vec3(guia, 1.0)), dot(outHw, vec3(guia, 1.0)));
#ifdef ZONES
    if (abs(hp.z) < 1e-8) discard;
#else
    if (hp.z <= 1e-4) {                               // al otro lado de la linea de fuga: fuera de la imagen
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
#endif
    vec2 wuv = hp.xy / hp.z;
#ifdef ZONES
    wuv = clamp(wuv, 0.0, 1.0);
#else
    if (wuv.x < 0.0 || wuv.x > 1.0 || wuv.y < 0.0 || wuv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
#endif

    // Mascara de solape: smoothstep por borde (l,r,t,b), elevada a blendPower y corregida con 1/blendGamma.
    // Se calcula sobre la coordenada de CONTENIDO (ya corregida la geometria): la rampa sigue a los bordes
    // de la imagen en la pared y la suma de dos proyectores sigue valiendo 1 aunque haya esquinas o malla.
#ifdef ZONES
    vec2 blendUv = cuv;
    vec2 sourceUv = zoneSource.xy + wuv * zoneSource.zw;
#else
    vec2 blendUv = wuv;
    vec2 sourceUv = wuv;
#endif
    float mask = 1.0;
    if (outBlend.x > 0.0) mask *= pow(smoothstep(0.0, outBlend.x, blendUv.x), outBlendPower);
    if (outBlend.y > 0.0) mask *= pow(smoothstep(0.0, outBlend.y, 1.0 - blendUv.x), outBlendPower);
    if (outBlend.z > 0.0) mask *= pow(smoothstep(0.0, outBlend.z, blendUv.y), outBlendPower);
    if (outBlend.w > 0.0) mask *= pow(smoothstep(0.0, outBlend.w, 1.0 - blendUv.y), outBlendPower);
    mask = pow(mask, 1.0 / outBlendGamma);

    // Region = porcion del lienzo virtual que cubre este proyector (la UI la dibuja sobre el lienzo).
    vec2 puv = outRegion.xy + sourceUv * outRegion.zw; // coordenada de lienzo, y hacia abajo
    vec2 guv = vec2(puv.x, 1.0 - puv.y);              // coordenada GL para los decks / titulo

    vec4 color = vec4(0.0, 0.0, 0.0, 1.0);
    if (!blackout && outCalibrationPattern == 0) {
#ifdef ZONES
        vec2 edge = hasOutline ? outlinePosition(su) : vec2(0.0);
        if (zoneMode == ZONE_OUTLINE) {
            color.rgb = outlineColor(edge, inside, zoneColor, outlineStroke, outlineMotion, outlineStyle);
        } else if (!inside) {
            color.rgb = vec3(0.0);
        } else if (zoneMode == ZONE_SCENE) {
#endif
        color.rgb = componer(guv);                    // mezcla de los decks A y B

        // Titulo.
        vec2 tuv = (guv - titleUvMin) / (titleUvMax - titleUvMin);
        if (tuv.x >= 0.0 && tuv.x <= 1.0 && tuv.y >= 0.0 && tuv.y <= 1.0) {
            float a = texture(titleTex, tuv).r;
            color.rgb = mix(color.rgb, vec3(1.0), a);
        }

#ifdef ZONES
        } else if (zoneMode == ZONE_COLOR) {
            color.rgb = zoneColor;
        } else if (zoneMode == ZONE_GRADIENT) {
            color.rgb = mix(zoneColor, zoneColor2, wuv.y);
        } else if (zoneMode == ZONE_SHADER) {
            color.rgb = texture(zoneTex, vec2(sourceUv.x, 1.0 - sourceUv.y)).rgb;
        } else if (zoneMode == ZONE_PULSE) {
            color.rgb = mix(zoneColor2, zoneColor, zonePulse);
        }
        color.rgb = applyAct(color.rgb, wuv, edge, inside);
        bool transparentOutline = (zoneMode == ZONE_OUTLINE || !inside) && !outTestPattern;
        if (transparentOutline && (max(color.r, max(color.g, color.b)) <= 0.0 || zoneLevel <= 0.0)) discard;
#endif
        color.rgb = calibrarColor(color.rgb, blendUv, mask);
#ifdef ZONES
        color.rgb *= zoneLevel;
#endif
    }

    // Test pattern overlay.
    if (outTestPattern && !blackout && outCalibrationPattern == 0) {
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

    // Carta de calibracion: reemplaza la escena si esta activa.
    if (outCalibrationPattern > 0 && !blackout) {
        vec3 chartColor;
        if (outCalibrationPattern == 1) {
            // Black: nivel de negro ajustado
            chartColor = vec3(0.0);
        } else if (outCalibrationPattern == 2) {
            // Gray ramp: puv.x
            chartColor = vec3(puv.x);
        } else {
            // RGB ramp: puv.x y tercios de puv.y
            float val = puv.x;
            if (puv.y < 1.0/3.0) {
                chartColor = vec3(val, 0.0, 0.0);
            } else if (puv.y < 2.0/3.0) {
                chartColor = vec3(0.0, val, 0.0);
            } else {
                chartColor = vec3(0.0, 0.0, val);
            }
        }

        color.rgb = calibrarColor(chartColor, blendUv, mask);
    }

    fragColor = color;
}
"""


def fragmento_salida(warp=False) -> str:
    """Fuente GLSL de la pasada de salida. Sin malla (False) el shader no paga nada por ella (los
    proyectores sin malla activa usan la variante simple). warp=True: malla evaluada por pixel con
    uniforms; warp="lut": la inversa de la malla se lee de una textura horneada (WarpLut)."""
    if not warp:
        return _SALIDA_CABECERA + _SALIDA_CUERPO
    if warp == "lut":
        cab = _SALIDA_CABECERA.replace("precision highp float;\n",
                                       "precision highp float;\n#define WARP\n#define WARP_LUT_W %d.0\n"
                                       "#define WARP_LUT_H %d.0\n" % (proyeccion.WARP_LUT_W, proyeccion.WARP_LUT_H), 1)
        return cab + _SALIDA_WARP_LUT + _SALIDA_CUERPO
    cab = _SALIDA_CABECERA.replace("precision highp float;\n",
                                   "precision highp float;\n#define WARP\n#define WARP_ITER %d\n"
                                   % proyeccion.WARP_ITERACIONES, 1)
    return cab + _SALIDA_WARP + _SALIDA_CUERPO


FRAGMENTO_SALIDA = fragmento_salida(False)
FRAGMENTO_SALIDA_WARP = fragmento_salida(True)
FRAGMENTO_SALIDA_WARP_LUT = fragmento_salida("lut")
_FUENTES = {False: FRAGMENTO_SALIDA, True: FRAGMENTO_SALIDA_WARP, "lut": FRAGMENTO_SALIDA_WARP_LUT,
            "zones": _SALIDA_CABECERA + _SALIDA_ZONAS + _SALIDA_CUERPO,
            "zoneCrossfade": _SALIDA_CABECERA + "#define ACT_CROSSFADE\n" + _SALIDA_ZONAS + _SALIDA_CUERPO}

# Como se dibuja la malla de deformacion: "lut" (LUT horneada, una lectura por pixel; es lo normal) o True
# (inversa por punto fijo con uniforms: variante de referencia, 10 ms mas cara en la Pi; la usan las pruebas).
MODO_WARP = "lut"


def _nueva_lut(gl):
    import warplut
    return warplut.WarpLut(gl, proyeccion.WARP_LUT_W, proyeccion.WARP_LUT_H)


def _recorte_efectivo(crop, snapshot):
    """Calcula los margenes efectivos (l, r, t, b) combinando el recorte de pantalla del output,
    los margenes globales y el intervalo horizontal cropStart/cropEnd. Devuelve (l, r, t, b)."""
    l, r, t, b = (crop[key] for key in "lrtb") if crop else (0.0, 0.0, 0.0, 0.0)
    ancho, alto = 1.0 - l - r, 1.0 - t - b
    wl = l + ancho * snapshot.get("left", 0.0)
    wr = r + ancho * snapshot.get("right", 0.0)
    wt = t + alto * snapshot.get("top", 0.0)
    wb = b + alto * snapshot.get("bottom", 0.0)
    width = 1.0 - wl - wr
    start = float(snapshot.get("cropStart", 0.0))
    end = float(snapshot.get("cropEnd", 1.0))

    if width <= 0.0 or end <= start:
        return (1.0, 1.0, wt, wb)
    return (wl + width * start, wr + width * (1.0 - end), wt, wb)


def _calibration_pattern_value(pattern):
    """Convierte el nombre del patron de calibracion a su valor entero para el shader."""
    if pattern == "black":
        return 1
    elif pattern == "gray":
        return 2
    elif pattern == "rgb":
        return 3
    return 0


class OutputPass:
    def __init__(self, gl, width, height, vao):
        self._gl = gl
        self._width, self._height = width, height
        self._vao = vao
        self._post = None
        self._variantes = {}            # {warp: [programa, cache de uniforms, ultima malla subida]}
        self._lut, self._lut_clave = None, None     # LUT horneada de la malla (modo "lut") y su malla
        self._zone_key = None
        self._zone_geometry = ()
        self._zone_arcs = ()
        self._zone_media = None
        self._program, self._uniform_cache = None, {}
        self._usar_variante(False)
        self._text_last = None
        self._text_size = (512, 32)
        self._text_tex_id = self._build_text_texture()
        self._calibrating = False       # si el output seleccionado esta calibrando en este draw

    def _build_program(self, variant=False):
        """Compile an output shader on first use."""
        return decks.compilar_programa(self._gl, decks.VERTICE_PANTALLA,
                                       _FUENTES[variant])

    def _usar_variante(self, warp):
        """Variante simple o de malla sin efectos de posproceso (se compila al primer uso)."""
        if warp not in self._variantes:
            self._variantes[warp] = [self._build_program(warp), {}, None]
        return self._variantes[warp]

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

    def _output_pass(self, enabled, warp):
        """(programa, cache de uniforms, estado de malla) de la variante pedida: con o sin malla de
        deformacion, con o sin efectos de posproceso. El estado de malla recuerda lo ya subido."""
        if not enabled:
            return self._usar_variante(warp)
        if self._post is None:
            from post_gl import PostProcess
            self._post = PostProcess(self._gl, FRAGMENTO_SALIDA, self._width, self._height)
        return self._post.program(enabled, _FUENTES[warp], warp)

    def _subir_geometria(self, estado, corners, keystone, warp, con_warp):
        """Homografia inversa (esquinas + keystone) y, si esta activa, la malla de deformacion.
        `estado` es la lista [programa, cache, ultima malla] de la variante en uso."""
        GL = self._gl
        h = proyeccion.homografia_inversa(corners or [[0.0, 0.0]] * 4, keystone)
        for nombre, fila in zip(("outHx", "outHy", "outHw"), h):
            GL.glUniform3f(self._loc(nombre), float(fila[0]), float(fila[1]), float(fila[2]))
        if con_warp == "lut":
            clave = (warp["cols"], warp["rows"], tuple(map(tuple, warp["points"])))
            if self._lut is None:
                self._lut = _nueva_lut(GL)
            if self._lut_clave != clave:              # se hornea solo cuando cambia la malla
                self._lut.bake(warp["cols"], warp["rows"], warp["points"])
                self._lut_clave = clave
            GL.glActiveTexture(GL.GL_TEXTURE4)
            GL.glBindTexture(GL.GL_TEXTURE_2D, self._lut.texture)
            GL.glUniform1i(self._loc("outWarpLut"), 4)
        elif con_warp:
            plano = proyeccion.aplanar_warp(warp)
            clave = (warp["cols"], warp["rows"], tuple(plano))
            if estado[2] != clave:                    # los uniforms persisten: solo se suben si cambian
                GL.glUniform2i(self._loc("outWarpN"), int(warp["cols"]), int(warp["rows"]))
                GL.glUniform2fv(self._loc("outWarp"), proyeccion.WARP_MAX * proyeccion.WARP_MAX, plano)
                estado[2] = clave

    def _draw_zones(self, zones, position, blackout, textures=None, offline=False):
        """Draw each contour inside its bounding rectangle, with cutouts on top."""
        GL = self._gl
        GL.glClearColor(0.0, 0.0, 0.0, 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        if self._zone_media is None and any(zone.get("_act") for zone in zones):
            self._zone_media = ZoneMedia(GL)
        if self._zone_media is not None:
            self._zone_media.retain(() if blackout else zones)
        if blackout:
            return

        geometry_key = tuple((zone["mode"] == "mask", tuple(map(tuple, zone["points"])))
                             for zone in zones)
        if geometry_key != self._zone_key:
            self._zone_geometry = tuple(zone_geometry(zone) for zone in zones)
            self._zone_arcs = tuple(outline_arc(zone["points"], self._width, self._height)
                                    if zone["mode"] != "mask" else () for zone in zones)
            self._zone_key = geometry_key
        ordered = sorted(range(len(zones)), key=lambda index: zones[index]["mode"] == "mask")
        GL.glEnable(GL.GL_SCISSOR_TEST)
        try:
            for index in ordered:
                zone = zones[index]
                bounds, inverse = self._zone_geometry[index]
                if not zone["enabled"]:
                    continue
                left, top, right, bottom = bounds
                style = zone.get("outline", DEFAULT_OUTLINE) if zone["mode"] == "outline" else None
                act = zone.get("_act")
                act_style = act["outline"] if act and act["content"] == "outline" else None
                previous = act.get("_previous") if act else None
                previous_style = previous["outline"] if previous and previous["content"] == "outline" else None
                styles = tuple(item for item in (style, act_style, previous_style) if item is not None)
                reach = math.ceil(max(map(outline_reach, styles), default=0))
                x0 = max(0, math.floor(left * self._width) - reach)
                x1 = min(self._width, math.ceil(right * self._width) + reach)
                y0 = max(0, math.floor(top * self._height) - reach)
                y1 = min(self._height, math.ceil(bottom * self._height) + reach)
                GL.glScissor(x0, self._height - y1, x1 - x0, y1 - y0)
                GL.glUniform1i(self._loc("zoneMode"), ZONE_MODES.index(zone["mode"]))
                points = zone["points"]
                GL.glUniform1i(self._loc("zonePointCount"), len(points))
                GL.glUniform2fv(self._loc("zonePoints"), len(points),
                                [coordinate for point in points for coordinate in point])
                if inverse is not None:
                    for uniform, row in zip(("outHx", "outHy", "outHw"), inverse):
                        GL.glUniform3f(self._loc(uniform), *row)
                    source = zone["source"]
                    GL.glUniform4f(self._loc("zoneSource"), *(source[key] for key in ("x", "y", "w", "h")))
                    for uniform, key in (("zoneColor", "color"), ("zoneColor2", "color2")):
                        rgb = tuple(channel / 255 for channel in bytes.fromhex(zone[key][1:]))
                        GL.glUniform3f(self._loc(uniform), *rgb)
                    GL.glUniform1f(self._loc("zoneLevel"), zone["level"])
                    if zone["mode"] == "shader":
                        GL.glActiveTexture(GL.GL_TEXTURE5)
                        GL.glBindTexture(GL.GL_TEXTURE_2D, (textures or {}).get(zone_shader_key(zone, self._width, self._height), 0))
                        GL.glUniform1i(self._loc("zoneTex"), 5)
                        GL.glActiveTexture(GL.GL_TEXTURE0)
                    if styles:
                        GL.glUniform2fv(self._loc("zoneArc"), len(points), self._zone_arcs[index])
                    if style:
                        upload_outline(GL, self._loc, style, position)
                    if zone["mode"] == "pulse":
                        cycles = position / zone["period"] + zone["phase"]
                        GL.glUniform1f(self._loc("zonePulse"), 0.5 - 0.5 * math.cos(math.tau * cycles))
                    if self._zone_media is not None:
                        aspect = (right - left) * self._width / ((bottom - top) * self._height)
                        self._zone_media.bind(self._loc, index, act, aspect, textures,
                                              self._width / self._height, offline)
                GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        finally:
            GL.glDisable(GL.GL_SCISSOR_TEST)

    def draw(self, snapshot, resultado, modo, frame, output_index):
        GL = self._gl
        text = "" if snapshot.get("_layers") else str(snapshot.get("text", ""))[:64]
        if "text" in (snapshot.get("deckA"), snapshot.get("deckB")):
            text = ""
        blackout = bool(snapshot.get("blackout", False))

        if text != self._text_last:
            self._render_text(text)
            self._text_last = text

        # Salida elegida (la de este proyector) y variante del shader: con malla de deformacion
        # activa se usa la variante #define WARP; si no, la simple, sin coste.
        outputs = snapshot.get("outputs") or []
        out = None
        if outputs:
            idx = output_index
            if idx < 0 or idx >= len(outputs):
                idx = 0
            out = outputs[idx]
        zones = out.get("zones") if out else None
        warp = out.get("warp") if out else None
        con_warp = MODO_WARP if not zones and proyeccion.warp_activo(warp) else False

        # Determinar si el output seleccionado esta calibrando
        calibrating = False
        if out:
            pattern = out.get("calibrationPattern", "off")
            calibrating = pattern in ("black", "gray", "rgb")
        self._calibrating = calibrating

        # Si hay carta de calibracion activa, no aplicar efectos de posproceso
        enabled = () if (blackout or calibrating) else active_effects(snapshot)
        variant = "zones" if zones else con_warp
        if zones:
            if any("_previous" in zone.get("_act", {}) for zone in zones):
                variant = "zoneCrossfade"
            elif out.get("_hasCrossfades"):
                # Compile before the first dissolve. Ordinary frames keep the single-source shader.
                self._output_pass(enabled, "zoneCrossfade")
        estado = self._output_pass(enabled, variant)
        self._program, self._uniform_cache = estado[0], estado[1]
        GL.glUseProgram(self._program)
        GL.glBindVertexArray(self._vao)
        if enabled:
            self._post.bind(enabled, snapshot, frame, self._loc)

        GL.glUniform3f(self._loc("iResolution"),
                       float(self._width), float(self._height), 1.0)
        GL.glUniform1i(self._loc("blackout"), 1 if blackout else 0)

        # Output uniforms.
        crop = out["crop"] if out else None
        GL.glUniform4f(self._loc("outCrop"), *_recorte_efectivo(crop, snapshot))
        if out:
            region = out["region"]
            blend = out["blend"]
            corners = out["corners"]

            GL.glUniform4f(self._loc("outRegion"),
                           float(region["x"]), float(region["y"]),
                           float(region["w"]), float(region["h"]))
            GL.glUniform4f(self._loc("outBlend"),
                           float(blend["l"]), float(blend["r"]),
                           float(blend["t"]), float(blend["b"]))
            GL.glUniform1f(self._loc("outBlendGamma"), float(out["blendGamma"]))
            GL.glUniform1f(self._loc("outBlendPower"), float(out["blendPower"]))

            # Gamma: multiplicar escalar por gammaRGB por canal
            gamma_scalar = float(out.get("gamma", 1.0))
            gamma_rgb = out.get("gammaRGB", {"r": 1.0, "g": 1.0, "b": 1.0})
            gr = gamma_scalar * float(gamma_rgb.get("r", 1.0))
            gg = gamma_scalar * float(gamma_rgb.get("g", 1.0))
            gb = gamma_scalar * float(gamma_rgb.get("b", 1.0))
            GL.glUniform3f(self._loc("outGammaRGB"), gr, gg, gb)

            # Black level
            black_level = out.get("blackLevel", {"r": 0.0, "g": 0.0, "b": 0.0})
            GL.glUniform3f(self._loc("outBlackLevel"),
                           float(black_level.get("r", 0.0)),
                           float(black_level.get("g", 0.0)),
                           float(black_level.get("b", 0.0)))

            # Calibration pattern
            pattern = out.get("calibrationPattern", "off")
            GL.glUniform1i(self._loc("outCalibrationPattern"), _calibration_pattern_value(pattern))

            GL.glUniform1f(self._loc("outBrightness"), float(out["brightness"]))
            if not zones:
                self._subir_geometria(estado, corners, float(snapshot.get("keystone", 0.0)), warp, con_warp)
            GL.glUniform1i(self._loc("outTestPattern"), 1 if out["testPattern"] else 0)
        else:
            GL.glUniform4f(self._loc("outRegion"), 0.0, 0.0, 1.0, 1.0)
            GL.glUniform4f(self._loc("outBlend"), 0.0, 0.0, 0.0, 0.0)
            GL.glUniform1i(self._loc("outTestPattern"), 0)
            GL.glUniform3f(self._loc("outGammaRGB"), 1.0, 1.0, 1.0)
            GL.glUniform3f(self._loc("outBlackLevel"), 0.0, 0.0, 0.0)
            GL.glUniform1i(self._loc("outCalibrationPattern"), 0)
            for name in ("outBlendGamma", "outBlendPower", "outBrightness"):
                GL.glUniform1f(self._loc(name), 1.0)
            self._subir_geometria(estado, None, 0.0, None, False)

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

        if zones:
            self._draw_zones(zones, snapshot.get("_projection_time", 0.0), blackout or not out["enabled"],
                             snapshot.get("_zone_textures"), snapshot.get("_offline", False))
        else:
            if self._zone_media is not None:
                self._zone_media.retain(())
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

    def finish(self, snapshot):
        if self._post is not None:
            history_active = (
                snapshot.get("feedback", 0) > 0
                or snapshot.get("feedback_warp", 0) > 0
                or snapshot.get("slit_scan", 0) > 0
            )
            if not snapshot.get("blackout") and history_active and not self._calibrating:
                self._post.capture()
            else:
                self._post.reset()

    def release(self):
        GL = self._gl
        if self._zone_media is not None:
            self._zone_media.close()
            self._zone_media = None
        if self._text_tex_id is not None:
            decks._borrar(GL, "Textures", self._text_tex_id)
            self._text_tex_id = None
        if self._lut is not None:
            self._lut.destroy()
            self._lut = None
        # _program aliases an owned variant/post program; do not delete it separately.
        for prog, _, _ in self._variantes.values():
            if prog is not None:
                GL.glDeleteProgram(prog)
        self._variantes.clear()
        self._uniform_cache.clear()
        if self._post is not None:
            self._post.release()
            self._post = None
