// Vector Star Wireframe
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = rotation speed
// Mando: 2 = size / scale
// Mando: 3 = glow intensity
// Mando: 4 = palette hue shift
// Descripcion: A rotating 3D wireframe star polyhedron with anti-aliased glowing edges and a trailing echo of three earlier frames.

const float PI = 3.14159265;

// Distance from point p to segment ab (2D)
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    vec2 ap = p - a;
    float t = clamp(dot(ap, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0);
    return length(ap - ab * t);
}

// Rotate a 3D point around Y and X
vec3 rotY(vec3 p, float a) {
    float c = cos(a), s = sin(a);
    return vec3(c * p.x + s * p.z, p.y, -s * p.x + c * p.z);
}
vec3 rotX(vec3 p, float a) {
    float c = cos(a), s = sin(a);
    return vec3(p.x, c * p.y - s * p.z, s * p.y + c * p.z);
}

// Project 3D point to 2D screen with perspective
vec2 project(vec3 p, float scale) {
    float z = 1.0 + p.z * 0.35;
    return vec2(p.x, p.y) * scale / z;
}

// Draw wireframe star (cube + diagonals + spikes) as glowing lines
float drawStar(vec2 uv, float t, float scale, float glow) {
    // 8 cube vertices
    vec3 v[8];
    v[0] = vec3(-1.0, -1.0, -1.0);
    v[1] = vec3( 1.0, -1.0, -1.0);
    v[2] = vec3( 1.0,  1.0, -1.0);
    v[3] = vec3(-1.0,  1.0, -1.0);
    v[4] = vec3(-1.0, -1.0,  1.0);
    v[5] = vec3( 1.0, -1.0,  1.0);
    v[6] = vec3( 1.0,  1.0,  1.0);
    v[7] = vec3(-1.0,  1.0,  1.0);

    // Rotate all vertices
    float ry = t * 0.7;
    float rx = t * 0.35 + 0.4;
    for (int i = 0; i < 8; i++) {
        v[i] = rotX(rotY(v[i], ry), rx);
    }

    // Project
    vec2 p[8];
    for (int i = 0; i < 8; i++) {
        p[i] = project(v[i], scale);
    }

    // Cube edges (12)
    int edges[12];
    edges[0] = 0; edges[1] = 1;
    edges[2] = 1; edges[3] = 2;
    edges[4] = 2; edges[5] = 3;
    edges[6] = 3; edges[7] = 0;
    edges[8] = 4; edges[9] = 5;
    edges[10] = 5; edges[11] = 6;

    float d = 1e9;
    // Cube edges
    for (int i = 0; i < 6; i++) {
        int a = edges[i * 2];
        int b = edges[i * 2 + 1];
        d = min(d, segDist(uv, p[a], p[b]));
    }
    // Top/bottom connections
    d = min(d, segDist(uv, p[6], p[7]));
    d = min(d, segDist(uv, p[7], p[4]));
    d = min(d, segDist(uv, p[4], p[5]));
    d = min(d, segDist(uv, p[5], p[6]));

    // Diagonals through center (spikes)
    vec2 center = vec2(0.0);
    d = min(d, segDist(uv, p[0], p[6]));
    d = min(d, segDist(uv, p[1], p[7]));
    d = min(d, segDist(uv, p[2], p[4]));
    d = min(d, segDist(uv, p[3], p[5]));

    // Glow falloff
    float w = 0.012;
    float line = smoothstep(w + 0.006, w - 0.004, d);
    float halo = exp(-d * 18.0) * glow;
    return line + halo * 0.6;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - iResolution.xy * 0.5) / iResolution.y;

    // Knobs
    float speed = mix(0.3, 1.8, mando1);
    float scale = mix(0.55, 1.15, mando2);
    float glow  = mix(0.4, 1.6, mando3);
    float hue   = mix(0.0, 1.0, mando4);

    // Palette
    vec3 colA = vec3(0.35 + hue * 0.4, 0.55 + hue * 0.2, 1.0 - hue * 0.3);
    vec3 colB = vec3(1.0 - hue * 0.4, 0.35 + hue * 0.5, 0.6 + hue * 0.3);

    // Background: subtle radial gradient
    float r = length(uv);
    vec3 bg = mix(vec3(0.02, 0.03, 0.06), vec3(0.08, 0.05, 0.12), smoothstep(0.0, 1.2, r));
    bg += vec3(0.03, 0.02, 0.05) * (1.0 - r);

    // Trailing echo: 3 earlier frames
    float t = iTime * speed;
    float acc = 0.0;
    for (int k = 0; k < 4; k++) {
        float tt = t - float(k) * 0.12;
        float s = drawStar(uv, tt, scale, glow);
        float fade = 1.0 - float(k) * 0.22;
        acc += s * fade;
    }

    // Colorize
    vec3 col = bg + acc * mix(colA, colB, 0.5 + 0.5 * sin(t * 0.6));

    // Slight vignette
    col *= 1.0 - r * 0.25;

    fragColor = vec4(col, 1.0);
}
