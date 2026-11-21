// Lissajous Copper Bobs
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = ribbon speed
// Mando: 2 = trail length
// Mando: 3 = bob size
// Mando: 4 = palette shift
// Descripcion: Demoscene copper-gradient bars behind a bright additive sine-wave ribbon of bobs tracing a Lissajous path with a fading trail.

const float PI = 3.141592653589793;

vec3 copper(float t) {
    t = fract(t);
    vec3 c1 = vec3(0.02, 0.02, 0.10);
    vec3 c2 = vec3(0.15, 0.45, 0.95);
    vec3 c3 = vec3(1.00, 0.45, 0.15);
    vec3 c4 = vec3(0.95, 0.85, 0.25);
    if (t < 0.25) return mix(c1, c2, t / 0.25);
    else if (t < 0.5) return mix(c2, c3, (t - 0.25) / 0.25);
    else if (t < 0.75) return mix(c3, c4, (t - 0.5) / 0.25);
    else return mix(c4, c1, (t - 0.75) / 0.25);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float speed = mix(0.25, 1.6, mando1);
    float trailLen = mix(6.0, 16.0, mando2);
    float bobSize = mix(0.03, 0.14, mando3);
    float palShift = mix(0.0, 1.0, mando4);

    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;

    // Copper horizontal bars backdrop
    float barT = uv.y * 2.0 + iTime * 0.15 + palShift;
    vec3 col = copper(barT) * 0.35;

    // Lissajous path
    float t = iTime * speed;
    vec2 center = vec2(0.0, 0.0);

    // Additive bobs along the trail
    for (int i = 0; i < 16; i++) {
        float fi = float(i);
        if (fi > trailLen) break;
        float tt = t - fi * 0.12;
        vec2 p = center + vec2(
            0.55 * sin(3.0 * tt),
            0.45 * sin(2.0 * tt + 1.0)
        );
        float d = length(uv - p);
        float fade = 1.0 - fi / trailLen;
        float glow = bobSize * (0.6 + 0.4 * fade);
        float a = smoothstep(glow, 0.0, d) * fade;
        vec3 bobCol = copper(palShift + fi * 0.08 + tt * 0.1);
        col += a * bobCol * 1.5;
    }

    fragColor = vec4(col, 1.0);
}
