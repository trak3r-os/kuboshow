// Título: Wireframe Cube 3D
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Rotation speed
// Mando: 2 = Line width
// Mando: 3 = Halo
// Mando: 4 = Line color
// A spinning cube with twelve projected edges and a soft neon halo.
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0);
    return length(p - (a + ab * t));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float pixel = 2.0 / iResolution.y;
    float t = iTime;

    float rotSpd = mix(0.3, 1.8, mando1);
    float lw = mix(0.75, 4.0, mando2) * pixel;
    float halo = mix(3.0, 26.0, mando3) * pixel;
    float hueCol = mando4;

    // Cube vertices
    vec3 v[8];
    v[0] = vec3(-1.0, -1.0, -1.0);
    v[1] = vec3( 1.0, -1.0, -1.0);
    v[2] = vec3( 1.0,  1.0, -1.0);
    v[3] = vec3(-1.0,  1.0, -1.0);
    v[4] = vec3(-1.0, -1.0,  1.0);
    v[5] = vec3( 1.0, -1.0,  1.0);
    v[6] = vec3( 1.0,  1.0,  1.0);
    v[7] = vec3(-1.0,  1.0,  1.0);

    // Rotate around Y, then X.
    float a = t * rotSpd;
    float ca = cos(a), sa = sin(a);
    float cb = cos(a * 0.7 + 1.0), sb = sin(a * 0.7 + 1.0);

    vec2 proj[8];
    for (int i = 0; i < 8; i++) {
        vec3 q = v[i];
        q = vec3(q.x * ca - q.z * sa, q.y, q.x * sa + q.z * ca);
        q = vec3(q.x, q.y * cb - q.z * sb, q.y * sb + q.z * cb);
        float persp = 1.2 / (3.2 - q.z);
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
    float core = 1.0 - smoothstep(max(0.0, lw - 0.5 * pixel), lw + 0.5 * pixel, best);
    float glow = (1.0 - smoothstep(lw * .5, lw + halo, best)) * mando3;
    vec3 col = edgeCol * (core + (1.0 - core) * glow * .65);

    fragColor = vec4(col, 1.0);
}
