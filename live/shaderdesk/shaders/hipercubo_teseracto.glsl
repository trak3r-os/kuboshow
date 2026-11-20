// Hipercubo (teseracto) wireframe 4D
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Velocidad de giro 4D
// Mando: 2 = Anchura de arista
// Mando: 3 = Intensidad del halo
// Mando: 4 = Color
// Descripcion: Teseracto wireframe proyectado girando en 4D.
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0);
    return length(p - (a + ab * t));
}

vec2 proj4(int i, float ca, float sa, float cb, float sb) {
    float x = (i & 1) == 1 ? 1.0 : -1.0;
    float y = (i & 2) == 2 ? 1.0 : -1.0;
    float z = (i & 4) == 4 ? 1.0 : -1.0;
    float w = (i & 8) == 8 ? 1.0 : -1.0;
    float nx = x * ca - w * sa;
    float nw = x * sa + w * ca;
    float ny = y * cb - z * sb;
    float persp = 1.0 / (3.0 - nw);
    return vec2(nx, ny) * persp;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float rotSpd = mix(0.3, 1.5, mando1);
    float lw = mix(0.005, 0.02, mando2);
    float halo = mix(0.2, 1.0, mando3);
    float hueCol = mando4;

    vec3 col = vec3(0.02, 0.02, 0.05);

    // Rotacion en plano XW y YZ
    float a = t * rotSpd;
    float ca = cos(a), sa = sin(a);
    float cb = cos(a * 0.6 + 1.0), sb = sin(a * 0.6 + 1.0);

    vec2 pr[16];
    for (int i = 0; i < 16; i++) pr[i] = proj4(i, ca, sa, cb, sb);

    // 32 aristas: eje a (0..3) y los 8 vertices que tienen ese bit a 0
    float best = 1e6;
    for (int k = 0; k < 32; k++) {
        int ax = k >> 3;
        int lo = k & 7;
        int mask = (1 << ax) - 1;
        int i0 = (lo & mask) | ((lo & ~mask) << 1);
        int i1 = i0 | (1 << ax);
        vec2 pa = pr[i0];
        vec2 pb = pr[i1];
        // una arista mas lejos que el ancho del halo no puede ser la mas cercana util
        best = min(best, segDist(p, pa, pb));
    }

    vec3 c = mix(vec3(0.4, 0.9, 1.0), vec3(1.0, 0.4, 0.9), hueCol);
    float core = smoothstep(lw, 0.0, best);
    float glow = smoothstep(lw * 6.0, 0.0, best) * halo;
    col += c * core + c * glow * 0.5;

    fragColor = vec4(col, 1.0);
}
