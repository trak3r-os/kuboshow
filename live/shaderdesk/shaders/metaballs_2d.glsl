// Mando: 1 = Cantidad
// Mando: 2 = Umbral
// Mando: 3 = Velocidad de orbita
// Mando: 4 = Brillo del borde
// Autor: Equipo de KuboShow Live
// Licencia: MIT
// Descripcion: Seis metaballs 2D con campo de energia, isolineas y borde de neon.

void mainImage(out vec4 color, in vec2 pix) {
    float t = iTime * speed * (0.3 + mando3 * 1.4);
    vec2 uv = (pix - 0.5 * iResolution.xy) / iResolution.y;
    int count = 2 + int(floor(mando1 * 4.99));
    float field = 0.0;
    for (int i = 0; i < 6; i++) {
        if (i >= count) break;
        float k = float(i);
        vec2 c = vec2(0.55 * sin(t * (0.7 + 0.23 * k) + k * 2.1),
                      0.30 * cos(t * (0.9 + 0.17 * k) + k * 1.3));
        float r = 0.10 + 0.02 * sin(t * 1.5 + k) + 0.04 * level;
        vec2 d = uv - c;
        field += r * r / (dot(d, d) + 1e-4);
    }
    float thr = 0.6 + mando2 * 1.2;
    float inside = smoothstep(thr - 0.03, thr + 0.03, field);
    float edge = exp(-abs(field - thr) * 14.0) * (0.5 + mando4 * 1.5);
    float iso = smoothstep(0.05, 0.0, abs(fract(field * 2.0) - 0.5) - 0.44) * smoothstep(0.1, 0.35, field) * 0.35 * (1.0 - inside * 0.5);
    vec3 a = 0.5 + 0.5 * cos(6.2831 * (hue + vec3(0.0, 0.33, 0.67)));
    vec3 b = 0.5 + 0.5 * cos(6.2831 * (hue + 0.5 + vec3(0.0, 0.2, 0.4)));
    vec3 col = vec3(0.015, 0.01, 0.04) + iso * a;
    col = mix(col, mix(b * 0.45, a * 0.8, clamp(field / (thr * 3.0), 0.0, 1.0)), inside);
    col += edge * vec3(0.9, 1.0, 1.0) * 0.7;
    color = vec4(col, 1.0);
}
