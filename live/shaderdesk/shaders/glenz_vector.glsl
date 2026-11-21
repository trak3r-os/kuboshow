// Glenz Glass Polyhedra
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = rotation speed
// Mando: 2 = size
// Mando: 3 = translucency / brightness
// Mando: 4 = colour shift (hue)
// Descripcion: Two interlocked translucent glass octahedra rotating with additive faces and bright edges over a dark gradient.

const float PI = 3.14159265;

// Rotation matrices
mat2 rot(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, -s, s, c);
}

// Signed distance-ish projection helper: project 3D point onto screen
vec2 proj(vec3 p) {
    return p.xy;
}

// Octahedron face contribution: additive translucent faces
// We build an octahedron from 8 triangular faces; each face is drawn as a filled triangle
// using barycentric-style inside test in projected 2D.
float triFill(vec2 uv, vec2 a, vec2 b, vec2 c) {
    // Inside when the point lies on the same side of all three edges (either winding).
    vec2 ab = b - a, bc = c - b, ca = a - c;
    float d1 = ab.x * (uv.y - a.y) - ab.y * (uv.x - a.x);
    float d2 = bc.x * (uv.y - b.y) - bc.y * (uv.x - b.x);
    float d3 = ca.x * (uv.y - c.y) - ca.y * (uv.x - c.x);
    float pos = step(0.0, d1) * step(0.0, d2) * step(0.0, d3);
    float neg = step(0.0, -d1) * step(0.0, -d2) * step(0.0, -d3);
    return max(pos, neg);
}

// Edge glow: distance to segment
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0);
    vec2 q = a + ab * t;
    return length(p - q);
}

// Draw one octahedron: returns additive colour contribution
vec3 octa(vec2 uv, float ang, float scale, float hue, float bright) {
    // Every vertex lies within `scale` of the origin and the edge glow reaches 0.012 beyond it,
    // so pixels outside this circle contribute nothing: skip the per-face work.
    if (length(uv) > scale + 0.015) return vec3(0.0);
    // Octahedron vertices in 3D: (±1,0,0),(0,±1,0),(0,0,±1)
    vec3 v[6];
    v[0] = vec3( 1.0, 0.0, 0.0);
    v[1] = vec3(-1.0, 0.0, 0.0);
    v[2] = vec3( 0.0, 1.0, 0.0);
    v[3] = vec3( 0.0,-1.0, 0.0);
    v[4] = vec3( 0.0, 0.0, 1.0);
    v[5] = vec3( 0.0, 0.0,-1.0);

    // Rotate around Y and X
    mat2 ry = rot(ang);
    mat2 rx = rot(ang * 0.7 + 1.3);
    vec3 p[6];
    for (int i = 0; i < 6; i++) {
        vec3 q = v[i];
        // rotate around Y
        q.xz = ry * q.xz;
        // rotate around X
        q.yz = rx * q.yz;
        p[i] = q * scale;
    }

    // Faces: 8 triangles connecting top/bottom to equator ring
    // top = v[2], bottom = v[3], equator = v[0],v[4],v[1],v[5]
    int eq[4];
    eq[0] = 0; eq[1] = 4; eq[2] = 1; eq[3] = 5;

    vec3 col = vec3(0.0);
    float edgeGlow = 0.0;

    // Face colours vary by hue
    for (int f = 0; f < 8; f++) {
        int i0, i1, i2;
        if (f < 4) {
            i0 = 2; // top
            i1 = eq[f];
            i2 = eq[(f + 1) % 4];
        } else {
            i0 = 3; // bottom
            i1 = eq[f - 4];
            i2 = eq[(f - 3) % 4];
        }
        vec2 a = proj(p[i0]);
        vec2 b = proj(p[i1]);
        vec2 c = proj(p[i2]);
        float fill = triFill(uv, a, b, c);
        // face tint
        float h = hue + float(f) * 0.12;
        vec3 fc = vec3(0.5 + 0.5 * cos(h * 6.2831),
                       0.5 + 0.5 * cos(h * 6.2831 + 2.094),
                       0.5 + 0.5 * cos(h * 6.2831 + 4.188));
        col += fc * fill * bright * 0.42;

        // edges
        edgeGlow += (1.0 - smoothstep(0.0, 0.012, segDist(uv, a, b)));
        edgeGlow += (1.0 - smoothstep(0.0, 0.012, segDist(uv, b, c)));
        edgeGlow += (1.0 - smoothstep(0.0, 0.012, segDist(uv, c, a)));
    }

    // bright edges
    vec3 edgeCol = vec3(1.0, 0.95, 0.8) * edgeGlow * bright * 0.55;
    return col + edgeCol;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;

    // Knobs
    float speed = mix(0.15, 1.6, mando1);
    float size  = mix(0.35, 0.85, mando2);
    float trans = mix(0.25, 1.1, mando3);
    float hue   = mix(0.0, 1.0, mando4);

    // Dark gradient background
    float r = length(uv);
    vec3 bg = mix(vec3(0.02, 0.03, 0.08), vec3(0.05, 0.02, 0.12), smoothstep(0.0, 1.2, r));
    bg += vec3(0.03, 0.05, 0.10) * (1.0 - smoothstep(0.0, 0.6, r));

    // Two interlocked octahedra
    float t = iTime * speed;
    vec3 c1 = octa(uv, t, size, hue, trans);
    vec3 c2 = octa(uv * 1.15 + vec2(0.08, -0.05), t * 1.3 + 1.7, size * 0.85, hue + 0.35, trans * 0.9);

    // Additive blend
    vec3 col = bg + c1 + c2;

    // Soft vignette
    col *= 1.0 - smoothstep(0.6, 1.4, r) * 0.35;

    // Tone-ish clamp
    col = clamp(col, 0.0, 1.5);

    fragColor = vec4(col, 1.0);
}
