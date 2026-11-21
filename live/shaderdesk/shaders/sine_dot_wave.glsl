// Sine Dot Wave
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = wave amplitude
// Mando: 2 = wave frequency
// Mando: 3 = dot density
// Mando: 4 = palette hue
// Descripcion: A grid of glowing dots with sine wave motion and color cycling

const float PI = 3.14159265359;
const float TAU = PI * 2.0;

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    uv.x *= iResolution.x / iResolution.y;

    // Knob mappings (more aggressive defaults)
    float amplitude = mix(0.5, 2.0, mando1);
    float frequency = mix(0.2, 3.0, mando2);
    float density = mix(0.02, 0.12, mando3);
    float hue = mix(0.0, 1.0, mando4);

    // Grid coordinates
    vec2 gridPos = floor(uv / density);
    vec2 gridUv = fract(uv / density);

    // Sine wave motion (faster animation)
    float wave = sin(gridPos.x * frequency + iTime * 6.0) * amplitude;
    float dist = length(gridUv - vec2(0.5, 0.5 + wave));

    // Extra bold dots with strong glow
    float size = mix(0.1, 0.4, mando1);
    float glow = smoothstep(size, size * 0.1, dist);

    // High-contrast color palette
    vec3 col = vec3(0.0);
    if (glow > 0.0) {
        float hueShift = hue + gridPos.y * 0.5 + iTime * 0.5;
        col = 0.5 + 0.5 * cos(TAU * (vec3(0.0, 0.33, 0.66) + hueShift) + vec3(0.0, 2.0, 4.0));
        col *= glow * 4.0; // Extra bright
        col = pow(col, vec3(2.5)); // More contrast
    }

    // Add strong background gradient
    col += 0.4 * (0.5 + 0.5 * cos(TAU * (uv.y + iTime * 0.4)));

    // Ensure full saturation
    col = mix(col, vec3(1.0), 0.5);

    // Add sharp edges to dots
    col *= smoothstep(0.0, 0.1, glow);

    // Brighten overall image
    col = pow(col, vec3(1.0/2.2)); // Gamma correction
    col *= 1.5;

    fragColor = vec4(col, 1.0);
}
