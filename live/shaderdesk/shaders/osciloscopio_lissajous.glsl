// Mando: 1 = Frecuencia horizontal
// Mando: 2 = Frecuencia vertical
// Mando: 3 = Deriva de fase
// Mando: 4 = Brillo del haz
// Autor: Equipo de KuboShow Live
// Licencia: MIT
// Descripcion: Curva de Lissajous de osciloscopio con haz brillante, persistencia de fosforo y retícula.

vec2 curve(float u, float a, float b, float ph, float amp) {
    return amp * vec2(sin(a * u + ph), sin(b * u));
}

float sdSeg2(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a, ba = b - a;
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    vec2 e = pa - ba * h;
    return dot(e, e);
}

void mainImage(out vec4 color, in vec2 pix) {
    float t = iTime * speed;
    vec2 p = (pix - 0.5 * iResolution.xy) / iResolution.y * 2.0;
    float a = 2.0 + floor(mando1 * 4.99);
    float b = 3.0 + floor(mando2 * 4.99);
    float ph = t * 0.35 * (0.3 + mando3 * 1.7);
    float amp = 0.62 + 0.18 * level;
    float head = fract(t * 0.12) * 6.2831853;
    float glow = 0.0;
    vec2 prev = curve(0.0, a, b, ph, amp);
    for (int i = 1; i <= 32; i++) {
        float u = float(i) / 32.0 * 6.2831853;
        vec2 cur = curve(u, a, b, ph, amp);
        float d2 = sdSeg2(p, prev, cur);
        float behind = mod(head - u, 6.2831853);
        float w = 0.18 + 0.82 * exp(-behind * 0.9);
        glow += w * 0.0045 / (d2 + 0.0045);
        prev = cur;
    }
    glow *= 0.17 + mando4 * 0.34;
    vec2 g = abs(fract(p * 2.5 + 0.5) - 0.5);
    float grid = smoothstep(0.012, 0.0, min(g.x, g.y)) * 0.10;
    float frame = smoothstep(0.0, 0.2, 1.0 - max(abs(p.x) / 1.7, abs(p.y)));
    vec3 a1 = 0.5 + 0.5 * cos(6.2831 * (hue + vec3(0.33, 0.0, 0.67)));
    vec3 col = vec3(0.01, 0.02, 0.02) + a1 * grid * frame * 0.6;
    col += a1 * (1.0 - exp(-glow * 1.4));
    col += vec3(1.0) * pow(max(glow - 0.8, 0.0), 1.5) * 0.4;
    color = vec4(col, 1.0);
}
