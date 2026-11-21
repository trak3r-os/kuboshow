"""Fuentes GLSL de los decks y su mezcla de salida."""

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

_PREAMBULO_SHADERTOY = """#version 300 es
precision highp float;
uniform vec3 iResolution;
uniform vec4 iMouse;
uniform float iTime;
uniform int iFrame;
uniform float hue;
uniform float level;
uniform float speed;
uniform float mando1;
uniform float mando2;
uniform float mando3;
uniform float mando4;
uniform bool blackout;
uniform float iBand1;
uniform float iBand2;
uniform float iBand3;
uniform float iBand4;
uniform float iBand5;
uniform float iBand6;
uniform float iBand7;
uniform float iBand8;
uniform float iOnset1;
uniform float iOnset2;
uniform float iOnset3;
uniform float iOnset4;
uniform float iOnset5;
uniform float iOnset6;
uniform float iOnset7;
uniform float iOnset8;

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
    vec4 bt = texture(deckB, uv);
    vec3 b = bt.rgb;
    // Alpha-aware modes: B is a cutout (alpha) laid over or cutting A; mix is B's opacity.
    if (deckBlend == 4) return mix(a, b, bt.a * deckMix);
    if (deckBlend == 5) return a * mix(1.0, bt.a, deckMix);
    if (deckBlend == 6) return a * mix(1.0, dot(b, vec3(0.299, 0.587, 0.114)), deckMix);
    vec3 base = mix(a, b, deckMix);
    vec3 op = base;
    if (deckBlend == 1) op = a + b;
    else if (deckBlend == 2) op = 1.0 - (1.0 - a) * (1.0 - b);
    else if (deckBlend == 3) op = a * b;
    float w = 1.0 - abs(2.0 * deckMix - 1.0);
    return mix(base, op, w);
}
"""
