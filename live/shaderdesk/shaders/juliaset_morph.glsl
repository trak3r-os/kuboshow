// Julia Set Morphing
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = zoom
// Mando: 2 = orbit speed
// Mando: 3 = colour cycling
// Mando: 4 = glow
// Descripcion: Animated Julia set with smooth colouring and glow effects

const float MAX_ITER = 32.0;
const float ESCAPE_RADIUS = 2.0;

vec3 hsv2rgb(vec3 c) {
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;

    // Time-based zoom oscillation
    float zoom = mix(0.5, 2.0, mando1);
    float timeScale = mix(0.1, 1.0, mando2);
    float t = iTime * timeScale;
    float zoomFactor = 1.0 + 0.2 * sin(t * 0.5);

    // Morphing Julia constant c
    float angle = t * 0.3;
    float radius = 0.7885; // Main cardioid radius
    vec2 c = radius * vec2(cos(angle), sin(angle));

    // Transform coordinates
    vec2 z = uv * zoom * zoomFactor;

    // Julia set iteration
    float iter = 0.0;
    for (int i = 0; i < 32; i++) {
        if (i >= int(MAX_ITER)) break;
        z = vec2(z.x * z.x - z.y * z.y, 2.0 * z.x * z.y) + c;
        if (dot(z, z) > ESCAPE_RADIUS * ESCAPE_RADIUS) {
            iter = float(i) + 1.0 - log(log(length(z))) / log(2.0);
            break;
        }
    }

    // Colouring
    float hue = mix(0.0, 1.0, mando3) + iter / MAX_ITER;
    float saturation = 0.8 + 0.2 * sin(t * 0.7);
    float value = (iter < MAX_ITER) ? 1.0 : 0.0;

    // Glow effect
    float glow = mix(0.0, 0.5, mando4);
    float glowFactor = exp(-0.5 * pow(length(uv), 2.0)) * glow;

    vec3 col = hsv2rgb(vec3(hue, saturation, value));
    col += glowFactor * vec3(1.0, 0.8, 0.6);

    fragColor = vec4(col, 1.0);
}
