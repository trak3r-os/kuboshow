// Kefrens Bars
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = wave frequency
// Mando: 2 = animation speed
// Mando: 3 = ribbon width
// Mando: 4 = palette hue
// Descripcion: Classic demoscene Kefrens bars where each scanline draws a vertical stripe whose x follows summed sines, building twisting coloured ribbons.

const float PI = 3.14159265;

vec3 palette(float t, float hueShift) {
    float h = fract(t + hueShift);
    vec3 c = vec3(
        0.5 + 0.5 * cos(2.0 * PI * (h + 0.00)),
        0.5 + 0.5 * cos(2.0 * PI * (h + 0.33)),
        0.5 + 0.5 * cos(2.0 * PI * (h + 0.66))
    );
    return c;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float y = uv.y;
    float x = uv.x;

    // Knobs mapped to sensible ranges
    float freq  = mix(1.5, 6.0, mando1);   // wave frequency
    float speed = mix(0.3, 2.0, mando2);   // animation speed
    float width = mix(0.02, 0.14, mando3); // ribbon width
    float hue   = mix(0.0, 1.0, mando4);   // palette hue shift

    float t = iTime * speed;

    // Sum of sines over scanline y -> x position of the stripe
    float wave =
        sin(y * freq * PI + t * 1.3) * 0.35 +
        sin(y * freq * 0.5 * PI - t * 0.9 + 1.7) * 0.25 +
        sin(y * freq * 1.7 * PI + t * 2.1 + 3.1) * 0.15;

    float center = 0.5 + wave;

    // Distance from stripe center along x
    float d = abs(x - center);

    // Stripe profile: soft edges, bright core
    float stripe = smoothstep(width, width * 0.35, d);
    stripe *= 0.85 + 0.15 * sin(y * 40.0 + t * 3.0);

    // Colour varies along y and with hue knob
    vec3 col = palette(y * 1.2 + t * 0.4, hue);
    col *= stripe;

    // Subtle background glow so overlapping ribbons accumulate
    float bg = 0.06 + 0.04 * sin(y * 6.0 + t);
    vec3 bgCol = palette(y * 0.5 + hue, hue) * bg;

    vec3 finalCol = col + bgCol;

    // Slight vignette for projection
    float vig = smoothstep(1.2, 0.2, length(uv - 0.5));
    finalCol *= 0.85 + 0.15 * vig;

    fragColor = vec4(finalCol, 1.0);
}
