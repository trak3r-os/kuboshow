// Moire Orbit Rings
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = ring frequency
// Mando: 2 = orbit speed
// Mando: 3 = contrast
// Mando: 4 = palette shift
// Descripcion: Three families of concentric rings whose centres orbit each other, producing smooth animated moire interference coloured by a cosine palette.

const float PI = 3.14159265;

vec3 palette(float t, float shift) {
    t = t + shift;
    return 0.5 + 0.5 * vec3(
        cos(2.0 * PI * (t + 0.00)),
        cos(2.0 * PI * (t + 0.33)),
        cos(2.0 * PI * (t + 0.66))
    );
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv - 0.5;
    p.x *= iResolution.x / iResolution.y;

    float freq = mix(6.0, 26.0, mando1);
    float speed = mix(0.15, 1.4, mando2);
    float contrast = mix(0.35, 1.6, mando3);
    float shift = mix(0.0, 1.0, mando4);

    float t = iTime * speed;

    // Three orbiting centres
    vec2 c1 = vec2(cos(t * 0.9), sin(t * 0.9)) * 0.22;
    vec2 c2 = vec2(cos(t * 1.3 + 2.1), sin(t * 1.3 + 2.1)) * 0.28;
    vec2 c3 = vec2(cos(t * 0.7 + 4.3), sin(t * 0.7 + 4.3)) * 0.18;

    float d1 = length(p - c1);
    float d2 = length(p - c2);
    float d3 = length(p - c3);

    // Ring fields
    float r1 = sin(d1 * freq * PI);
    float r2 = sin(d2 * freq * PI + 0.6);
    float r3 = sin(d3 * freq * PI + 1.2);

    // Moire interference
    float m = r1 * r2 + r2 * r3 + r3 * r1;
    m = m / 3.0;

    // Smooth contrast shaping
    float v = 0.5 + 0.5 * m;
    v = pow(v, contrast);

    // Radial vignette-ish glow
    float glow = smoothstep(0.85, 0.0, length(p));
    v = mix(v, v * glow, 0.35);

    vec3 col = palette(v * 1.2 + t * 0.15, shift);
    col *= (0.55 + 0.45 * v);

    fragColor = vec4(col, 1.0);
}
