// Rotating Jelly Cube
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = rotation speed
// Mando: 2 = wobble amount
// Mando: 3 = cube size
// Mando: 4 = palette shift
// Descripcion: A neon flat-shaded jelly cube wobbles and rotates over a starry gradient backdrop.

const float PI = 3.14159265;

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

// Analytic ray-box intersection (slab method). Returns t or -1.
float rayBox(vec3 ro, vec3 rd, vec3 halfSize) {
    vec3 inv = 1.0 / rd;
    vec3 tmin = (-halfSize - ro) * inv;
    vec3 tmax = ( halfSize - ro) * inv;
    vec3 tlo = min(tmin, tmax);
    vec3 thi = max(tmin, tmax);
    float t0 = max(max(tlo.x, tlo.y), tlo.z);
    float t1 = min(min(thi.x, thi.y), thi.z);
    if (t1 < t0 || t1 < 0.0) return -1.0;
    return max(t0, 0.0);
}

vec3 palette(float h) {
    // cheap neon palette via cos
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.0, 0.33, 0.67);
    return a + b * cos(6.28318 * (c * h + d));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float aspect = iResolution.x / iResolution.y;
    p.x *= aspect;

    // Knobs
    float rotSpeed = mix(0.15, 1.4, mando1);
    float wobble   = mix(0.02, 0.35, mando2);
    float cubeSize = mix(0.55, 1.15, mando3);
    float hueShift = mix(0.0, 1.0, mando4);

    // Backdrop: gradient + stars
    float t = iTime;
    vec3 bgTop = palette(hueShift * 0.5 + 0.15);
    vec3 bgBot = palette(hueShift * 0.5 + 0.55);
    float g = smoothstep(-1.0, 1.0, p.y);
    vec3 bg = mix(bgBot, bgTop, g) * 0.35;

    // Stars
    vec2 sp = p * 6.0;
    vec2 cell = floor(sp);
    float h = hash(cell);
    float star = step(0.92, h) * smoothstep(0.5, 0.0, length(fract(sp) - 0.5));
    float twinkle = 0.6 + 0.4 * sin(t * 1.5 + h * 40.0);
    bg += star * twinkle * palette(hueShift + h) * 0.9;

    // Camera
    vec3 ro = vec3(0.0, 0.0, 3.2);
    vec3 rd = normalize(vec3(p.x, p.y, -2.5));

    // Rotation
    float ang = t * rotSpeed;
    float ca = cos(ang), sa = sin(ang);
    float cb = cos(ang * 0.7 + 1.3), sb = sin(ang * 0.7 + 1.3);

    // Rotate ray into cube space (inverse rotation)
    vec3 r = rd;
    // rotate around Y
    vec3 r1 = vec3(ca * r.x - sa * r.z, r.y, sa * r.x + ca * r.z);
    // rotate around X
    vec3 r2 = vec3(r1.x, cb * r1.y - sb * r1.z, sb * r1.y + cb * r1.z);
    vec3 ro2 = vec3(ca * ro.x - sa * ro.z, ro.y, sa * ro.x + ca * ro.z);
    ro2 = vec3(ro2.x, cb * ro2.y - sb * ro2.z, sb * ro2.y + cb * ro2.z);

    // Jelly wobble: damped sine per axis
    float w1 = wobble * sin(t * 2.3 + 0.0) * 0.5;
    float w2 = wobble * sin(t * 1.7 + 1.1) * 0.5;
    float w3 = wobble * sin(t * 2.9 + 2.2) * 0.5;
    vec3 halfSize = vec3(cubeSize + w1, cubeSize + w2, cubeSize + w3);

    float tt = rayBox(ro2, r2, halfSize);

    vec3 col = bg;

    if (tt > 0.0) {
        vec3 hit = ro2 + r2 * tt;
        // Face normal in cube space
        vec3 n;
        float ax = abs(hit.x / halfSize.x);
        float ay = abs(hit.y / halfSize.y);
        float az = abs(hit.z / halfSize.z);
        if (ax > ay && ax > az) n = vec3(sign(hit.x), 0.0, 0.0);
        else if (ay > az) n = vec3(0.0, sign(hit.y), 0.0);
        else n = vec3(0.0, 0.0, sign(hit.z));

        // Face colour by normal direction
        float fh = hueShift + (n.x * 0.25 + n.y * 0.5 + n.z * 0.75);
        vec3 faceCol = palette(fh);

        // Flat shading with slight light
        vec3 lightDir = normalize(vec3(0.6, 0.8, 0.5));
        float diff = 0.55 + 0.45 * max(dot(n, lightDir), 0.0);
        col = faceCol * diff;

        // Edge glow: distance to nearest face boundary
        vec3 q = hit / halfSize;
        float edge = min(min(abs(abs(q.x) - 1.0), abs(abs(q.y) - 1.0)), abs(abs(q.z) - 1.0));
        float glow = smoothstep(0.12, 0.0, edge);
        col += palette(hueShift + 0.5) * glow * 1.2;

        // Subtle inner shimmer
        float shim = 0.15 * sin(t * 3.0 + hit.x * 4.0 + hit.y * 3.0);
        col += faceCol * shim;
    }

    // Vignette
    float v = 1.0 - 0.35 * length(p);
    col *= v;

    fragColor = vec4(col, 1.0);
}
