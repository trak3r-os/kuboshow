// Neon Rotozoomer
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = rotation speed
// Mando: 2 = zoom amount
// Mando: 3 = pattern density
// Mando: 4 = palette shift
// Descripcion: A neon XOR checkerboard rotozoomer that spins and breathes, with MIDI knobs controlling speed, zoom, density and hue.

const float PI = 3.14159265;

vec3 palette(float t) {
    // cheap neon palette: cyan -> magenta -> yellow -> cyan
    vec3 a = vec3(0.15, 0.85, 1.00);
    vec3 b = vec3(1.00, 0.25, 0.85);
    vec3 c = vec3(1.00, 0.95, 0.30);
    float s = sin(t * PI * 2.0);
    float s2 = sin(t * PI * 4.0 + 1.3);
    vec3 col = mix(a, b, 0.5 + 0.5 * s);
    col = mix(col, c, 0.35 + 0.35 * s2);
    return col;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - iResolution.xy * 0.5) / iResolution.y;

    // knobs mapped to sensible ranges
    float rotSpeed = mix(0.15, 1.10, mando1);      // rad/s
    float zoomAmt  = mix(0.35, 1.60, mando2);      // zoom oscillation amplitude
    float density  = mix(2.0, 14.0, mando3);       // pattern cells per unit
    float hueShift = mix(0.0, 1.0, mando4);        // palette phase

    // smooth, loop-free animation: rotation slowly reverses via sin
    float ang = rotSpeed * iTime + 0.6 * sin(iTime * 0.35);
    float zoom = 1.0 + zoomAmt * (0.5 + 0.5 * sin(iTime * 0.9));

    // rotate and zoom the plane
    float c = cos(ang);
    float s = sin(ang);
    vec2 p = vec2(uv.x * c - uv.y * s, uv.x * s + uv.y * c) * zoom;

    // tiling XOR checker pattern
    vec2 q = p * density;
    float ix = floor(q.x);
    float iy = floor(q.y);
    float checker = mod(ix + iy, 2.0);

    // bold neon bands: alternate bright/dark cells with soft edges
    float fx = fract(q.x);
    float fy = fract(q.y);
    float edgeX = smoothstep(0.0, 0.08, fx) * smoothstep(1.0, 0.92, fx);
    float edgeY = smoothstep(0.0, 0.08, fy) * smoothstep(1.0, 0.92, fy);
    float cell = edgeX * edgeY;

    // XOR-like neon colouring
    float t1 = checker + hueShift;
    float t2 = mod(ix * 0.13 + iy * 0.17 + hueShift, 1.0);
    vec3 colA = palette(t1);
    vec3 colB = palette(t2);

    vec3 col = mix(colA, colB, checker);
    col *= 0.55 + 0.45 * cell;

    // subtle radial vignette glow
    float r = length(uv);
    float glow = 1.0 - smoothstep(0.2, 1.1, r);
    col += palette(hueShift + 0.25) * glow * 0.18;

    // gentle brightness pulse
    col *= 0.9 + 0.1 * sin(iTime * 1.7);

    fragColor = vec4(col, 1.0);
}
