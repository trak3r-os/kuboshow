// Lava Lamp Metaballs
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = blob size
// Mando: 2 = motion speed
// Mando: 3 = merge softness
// Mando: 4 = palette hue
// Descripcion: Slow sine-driven metaballs merge into a glowing lava-lamp field with soft rim and halo.

const int NB = 8;

float smin(float a, float b, float k) {
    float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
    return mix(b, a, h) - k * h * (1.0 - h);
}

vec3 palette(float t, float hue) {
    vec3 c1 = vec3(0.95, 0.35, 0.15);
    vec3 c2 = vec3(0.85, 0.15, 0.55);
    vec3 c3 = vec3(0.25, 0.55, 0.95);
    vec3 c4 = vec3(0.95, 0.85, 0.35);
    float h = fract(t + hue);
    vec3 a = mix(c1, c2, smoothstep(0.0, 0.5, h));
    vec3 b = mix(c3, c4, smoothstep(0.5, 1.0, h));
    return mix(a, b, smoothstep(0.25, 0.75, h));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;

    float sizeK = mix(0.10, 0.26, mando1);
    float speedK = mix(0.25, 1.10, mando2);
    float softK = mix(0.05, 0.22, mando3);
    float hueK = mix(0.0, 1.0, mando4);

    float t = iTime * speedK;

    float field = 1e6;
    for (int i = 0; i < NB; i++) {
        float fi = float(i);
        float ang = fi * 0.785398 + t * (0.35 + 0.15 * fi);
        float rad = 0.30 + 0.10 * sin(t * 0.7 + fi * 1.3);
        vec2 c = vec2(cos(ang) * rad, sin(ang) * rad * 0.85);
        c += vec2(sin(t * 0.5 + fi) * 0.06, cos(t * 0.6 + fi * 1.7) * 0.06);
        float r = sizeK * (0.85 + 0.35 * sin(t * 1.1 + fi * 2.1));
        float d = length(uv - c) - r;
        field = smin(field, d, softK);
    }

    // inner body
    float body = smoothstep(0.02, -0.06, field);
    // soft rim
    float rim = smoothstep(0.06, -0.02, field) - body;
    // outer halo
    float halo = smoothstep(0.35, 0.0, field) * 0.55;

    vec3 col = vec3(0.04, 0.03, 0.08);

    // inner gradient based on position and time
    float g = 0.5 + 0.5 * sin(uv.x * 3.0 + uv.y * 2.5 + t * 0.8);
    vec3 inner = palette(g, hueK) * (0.55 + 0.45 * body);
    col += inner * body;

    // rim glow
    vec3 rimCol = palette(fract(g + 0.35), hueK);
    col += rimCol * rim * 1.4;

    // halo
    vec3 haloCol = palette(fract(g + 0.6), hueK);
    col += haloCol * halo;

    // subtle vignette-free background tint
    col += vec3(0.05, 0.02, 0.10) * (1.0 - length(uv) * 0.6);

    fragColor = vec4(col, 1.0);
}
