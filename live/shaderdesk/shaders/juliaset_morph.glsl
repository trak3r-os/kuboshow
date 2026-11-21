// Julia Set Morphing
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = zoom amplitude
// Mando: 2 = c orbit speed
// Mando: 3 = colour cycling speed
// Mando: 4 = glow intensity
// Descripcion: A morphing Julia set whose constant orbits near the main cardioid, with smooth colouring, slow zoom oscillation and adjustable glow.

const int MAX_ITER = 32;

vec3 palette(float t) {
    // cheap cosine palette, no pow/exp
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.0, 0.33, 0.67);
    return a + b * cos(6.28318 * (c * t + d));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;

    // knobs
    float zoomAmp = mix(0.15, 0.55, mando1);
    float orbitSpeed = mix(0.05, 0.35, mando2);
    float colourSpeed = mix(0.05, 0.6, mando3);
    float glow = mix(0.3, 1.4, mando4);

    // slow zoom oscillation
    float zoom = 1.0 + zoomAmp * sin(iTime * 0.25);
    vec2 p = uv * zoom;

    // c orbits near main cardioid
    float ang = iTime * orbitSpeed;
    float r = 0.28 + 0.12 * sin(ang * 1.7);
    vec2 c = vec2(r * cos(ang), r * sin(ang));

    // Julia iteration
    vec2 z = p;
    float smoothCol = 0.0;
    bool escaped = false;

    for (int i = 0; i < MAX_ITER; i++) {
        float x = z.x;
        float y = z.y;
        float nx = x * x - y * y + c.x;
        float ny = 2.0 * x * y + c.y;
        z = vec2(nx, ny);
        float m2 = nx * nx + ny * ny;
        if (m2 > 4.0) {
            // smooth colouring: fractional iteration count
            float frac = float(i) + 1.0 - log(m2 / 4.0) / log(2.0);
            smoothCol = frac;
            escaped = true;
            break;
        }
    }

    vec3 col;
    if (escaped) {
        float t = smoothCol / float(MAX_ITER);
        col = palette(t * 1.5 + iTime * colourSpeed);
        // glow near boundary
        float edge = 1.0 - abs(t - 0.5) * 2.0;
        col += glow * edge * vec3(0.4, 0.6, 1.0);
    } else {
        // interior: dark with subtle pulse
        float pulse = 0.5 + 0.5 * sin(iTime * colourSpeed);
        col = vec3(0.05, 0.02, 0.08) + pulse * vec3(0.15, 0.05, 0.25);
    }

    // vignette
    float v = 1.0 - dot(uv, uv) * 0.6;
    col *= v;

    fragColor = vec4(col, 1.0);
}
