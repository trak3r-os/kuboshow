// Self-drawing wireframe cube
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Velocidad de dibujo
// Mando: 2 = Anchura de linea
// Mando: 3 = Intensidad del halo
// Mando: 4 = Color de la linea
// Descripcion: Wireframe cube whose 12 edges are drawn one after another by a bright pen tip, held, then erased in the same order while the cube keeps turning.
float subSegDist(vec2 p, vec2 a, vec2 b, float t0, float t1) {
    vec2 ab = b - a;
    float t = dot(p - a, ab) / max(dot(ab, ab), 1e-6);
    return length(p - (a + ab * clamp(t, t0, t1)));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 p = (fragCoord * 2.0 - iResolution.xy) / iResolution.y;
    float lw = mix(0.006, 0.03, mando2);
    float halo = mix(0.3, 1.6, mando3);
    float cycle = mix(14.0, 5.0, mando1);          // seconds per draw / hold / erase loop
    float c = fract(iTime / cycle);
    float drawn = clamp(c / 0.55, 0.0, 1.0) * 12.0;          // edges drawn so far
    float erased = clamp((c - 0.8) / 0.2, 0.0, 1.0) * 12.0;  // edges erased so far

    float a = iTime * 0.45;
    float ca = cos(a), sa = sin(a);
    float cb = cos(a * 0.6 + 1.0), sb = sin(a * 0.6 + 1.0);
    vec2 proj[8];
    for (int i = 0; i < 8; i++) {
        vec3 q = vec3((i & 1) == 0 ? -1.0 : 1.0, (i & 2) == 0 ? -1.0 : 1.0, (i & 4) == 0 ? -1.0 : 1.0);
        q = vec3(q.x * ca - q.z * sa, q.y, q.x * sa + q.z * ca);
        q = vec3(q.x, q.y * cb - q.z * sb, q.y * sb + q.z * cb);
        proj[i] = q.xy * (1.9 / (3.2 - q.z));
    }

    vec3 line = mix(vec3(0.35, 0.95, 1.0), vec3(1.0, 0.4, 0.85), mando4);
    vec3 col = vec3(0.02, 0.02, 0.05);
    float core = 0.0;
    float glow = 0.0;
    float tip = 0.0;
    for (int e = 0; e < 12; e++) {
        // Vertex bits: x = 1, y = 2, z = 4. Edges 0-3 run along x, 4-7 along y, 8-11 along z.
        int k = e - 4;
        int i0 = e < 4 ? e * 2 : (e < 8 ? (k / 2) * 4 + k % 2 : e - 8);
        int i1 = i0 + (e < 4 ? 1 : (e < 8 ? 2 : 4));
        float t1 = clamp(drawn - float(e), 0.0, 1.0);
        float t0 = clamp(erased - float(e), 0.0, 1.0);
        if (t1 <= t0) continue;
        vec2 pa = proj[i0];
        vec2 pb = proj[i1];
        float d = subSegDist(p, pa, pb, t0, t1);
        core = max(core, smoothstep(lw, lw * 0.35, d));
        glow = max(glow, smoothstep(lw * 7.0, 0.0, d));
        if (t1 < 1.0 && t0 == 0.0) {
            float dh = length(p - mix(pa, pb, t1));
            tip = max(tip, smoothstep(lw * 5.0, 0.0, dh));
        }
    }
    col += line * (core + glow * halo * 0.45) + vec3(1.0) * tip * 0.9;
    fragColor = vec4(col, 1.0);
}
