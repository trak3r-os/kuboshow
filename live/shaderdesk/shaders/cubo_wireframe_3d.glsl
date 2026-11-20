// Cubo wireframe 3D giratorio
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Velocidad de giro
// Mando: 2 = Anchura de arista
// Mando: 3 = Intensidad del halo
// Mando: 4 = Color de aristas
// Descripcion: Cubo wireframe 3D giratorio con 12 aristas proyectadas y halo.
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0);
    return length(p - (a + ab * t));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float rotSpd = mix(0.3, 1.8, mando1);
    float lw = mix(0.006, 0.025, mando2);
    float halo = mix(0.2, 1.2, mando3);
    float hueCol = mando4;

    vec3 col = vec3(0.03, 0.03, 0.06);

    // Vertices del cubo
    vec3 v[8];
    v[0] = vec3(-1.0, -1.0, -1.0);
    v[1] = vec3( 1.0, -1.0, -1.0);
    v[2] = vec3( 1.0,  1.0, -1.0);
    v[3] = vec3(-1.0,  1.0, -1.0);
    v[4] = vec3(-1.0, -1.0,  1.0);
    v[5] = vec3( 1.0, -1.0,  1.0);
    v[6] = vec3( 1.0,  1.0,  1.0);
    v[7] = vec3(-1.0,  1.0,  1.0);

    // Rotacion
    float a = t * rotSpd;
    float ca = cos(a), sa = sin(a);
    float cb = cos(a * 0.7 + 1.0), sb = sin(a * 0.7 + 1.0);

    vec2 proj[8];
    for (int i = 0; i < 8; i++) {
        vec3 q = v[i];
        // rotar Y
        q = vec3(q.x * ca - q.z * sa, q.y, q.x * sa + q.z * ca);
        // rotar X
        q = vec3(q.x, q.y * cb - q.z * sb, q.y * sb + q.z * cb);
        float persp = 1.0 / (2.5 - q.z);
        proj[i] = vec2(q.x * persp, q.y * persp);
    }

    int edges[24];
    edges[0] = 0; edges[1] = 1;
    edges[2] = 1; edges[3] = 2;
    edges[4] = 2; edges[5] = 3;
    edges[6] = 3; edges[7] = 0;
    edges[8] = 4; edges[9] = 5;
    edges[10] = 5; edges[11] = 6;
    edges[12] = 6; edges[13] = 7;
    edges[14] = 7; edges[15] = 4;
    edges[16] = 0; edges[17] = 4;
    edges[18] = 1; edges[19] = 5;
    edges[20] = 2; edges[21] = 6;
    edges[22] = 3; edges[23] = 7;

    float best = 1e6;
    for (int e = 0; e < 12; e++) {
        vec2 a2 = proj[edges[e * 2]];
        vec2 b2 = proj[edges[e * 2 + 1]];
        float d = segDist(p, a2, b2);
        best = min(best, d);
    }

    vec3 edgeCol = mix(vec3(0.4, 0.9, 1.0), vec3(1.0, 0.4, 0.9), hueCol);
    float core = smoothstep(lw, 0.0, best);
    float glow = smoothstep(lw * 6.0, 0.0, best) * halo;
    col += edgeCol * core + edgeCol * glow * 0.5;

    fragColor = vec4(col, 1.0);
}
