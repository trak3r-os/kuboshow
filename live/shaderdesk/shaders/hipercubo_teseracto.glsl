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

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float rotSpd = mix(0.3, 1.5, mando1);
    float lw = mix(0.005, 0.02, mando2);
    float halo = mix(0.2, 1.0, mando3);
    float hueCol = mando4;

    vec3 col = vec3(0.02, 0.02, 0.05);

    // 16 vertices del teseracto
    vec4 v[16];
    for (int i = 0; i < 16; i++) {
        float x = (i & 1) == 1 ? 1.0 : -1.0;
        float y = (i & 2) == 2 ? 1.0 : -1.0;
        float z = (i & 4) == 4 ? 1.0 : -1.0;
        float w = (i & 8) == 8 ? 1.0 : -1.0;
        v[i] = vec4(x, y, z, w);
    }

    // Rotacion en plano XW y YZ
    float a = t * rotSpd;
    float ca = cos(a), sa = sin(a);
    float cb = cos(a * 0.6 + 1.0), sb = sin(a * 0.6 + 1.0);

    vec2 proj[16];
    for (int i = 0; i < 16; i++) {
        vec4 q = v[i];
        // rotar XW
        float nx = q.x * ca - q.w * sa;
        float nw = q.x * sa + q.w * ca;
        // rotar YZ
        float ny = q.y * cb - q.z * sb;
        float nz = q.y * sb + q.z * cb;
        vec4 r = vec4(nx, ny, nz, nw);
        // Proyeccion 4D -> 2D con perspectiva
        float persp = 1.0 / (3.0 - r.w);
        proj[i] = vec2(r.x * persp, r.y * persp);
    }

    // Aristas: pares que difieren en un bit
    float best = 1e6;
    for (int i = 0; i < 16; i++) {
        for (int j = i + 1; j < 16; j++) {
            int diff = i ^ j;
            // Solo aristas: diferencia es potencia de 2
            if (diff == 1 || diff == 2 || diff == 4 || diff == 8) {
                float d = segDist(p, proj[i], proj[j]);
                best = min(best, d);
            }
        }
    }

    vec3 c = mix(vec3(0.4, 0.9, 1.0), vec3(1.0, 0.4, 0.9), hueCol);
    float core = smoothstep(lw, 0.0, best);
    float glow = smoothstep(lw * 6.0, 0.0, best) * halo;
    col += c * core + c * glow * 0.5;

    fragColor = vec4(col, 1.0);
}
