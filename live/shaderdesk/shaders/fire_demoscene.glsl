// Fire
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = flame height
// Mando: 2 = turbulence
// Mando: 3 = speed
// Mando: 4 = palette (blue / fire / green)
// Descripcion: Rising layered noise flames with a temperature gradient mapped to a black-red-orange-yellow-white palette and horizontal turbulence.

const float PI = 3.14159265;

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash(i);
    float b = hash(i + vec2(1.0, 0.0));
    float c = hash(i + vec2(0.0, 1.0));
    float d = hash(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float amp = 0.5;
    for (int i = 0; i < 5; i++) {
        v += amp * noise(p);
        p *= 2.03;
        amp *= 0.5;
    }
    return v;
}

vec3 palette(float t, float mode) {
    // mode: 0 fire, 1 blue, 2 green
    vec3 c0 = vec3(0.0, 0.0, 0.0);
    vec3 c1 = vec3(0.55, 0.05, 0.02);
    vec3 c2 = vec3(1.0, 0.35, 0.05);
    vec3 c3 = vec3(1.0, 0.85, 0.25);
    vec3 c4 = vec3(1.0, 1.0, 0.95);

    if (mode > 0.5 && mode < 1.5) {
        c1 = vec3(0.02, 0.10, 0.55);
        c2 = vec3(0.05, 0.35, 1.0);
        c3 = vec3(0.35, 0.75, 1.0);
        c4 = vec3(0.85, 1.0, 1.0);
    } else if (mode >= 1.5) {
        c1 = vec3(0.02, 0.35, 0.10);
        c2 = vec3(0.10, 0.85, 0.30);
        c3 = vec3(0.55, 1.0, 0.55);
        c4 = vec3(0.95, 1.0, 0.85);
    }

    if (t < 0.25) return mix(c0, c1, t / 0.25);
    if (t < 0.5) return mix(c1, c2, (t - 0.25) / 0.25);
    if (t < 0.75) return mix(c2, c3, (t - 0.5) / 0.25);
    return mix(c3, c4, (t - 0.75) / 0.25);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;

    float height = mix(0.35, 1.15, mando1);
    float turb = mix(0.15, 1.1, mando2);
    float speed = mix(0.4, 2.2, mando3);
    float mode = mando4 < 0.33 ? 1.0 : (mando4 > 0.66 ? 2.0 : 0.0); // middle (default) = fire, low = blue, high = green

    float t = iTime * speed;

    // Vertical coordinate: 0 at bottom, 1 at top
    float y = uv.y;

    // Horizontal turbulence
    float x = uv.x;
    float wobble = sin(x * 6.0 + t * 1.3) * 0.06 * turb
                 + sin(x * 13.0 - t * 2.1) * 0.03 * turb;

    // Layered scrolling noise
    vec2 p = vec2(x * 3.0 + wobble, y * 4.0 - t * 1.6);
    float n1 = fbm(p);
    float n2 = fbm(p * 1.7 + vec2(t * 0.4, -t * 0.9));
    float n3 = fbm(p * 2.9 + vec2(-t * 0.7, t * 0.5));

    float flame = n1 * 0.55 + n2 * 0.30 + n3 * 0.15;

    // Flame height mask: fade with height
    float hMask = smoothstep(height, height - 0.55, y);
    // Bottom glow
    float bottom = smoothstep(0.0, 0.25, y);

    // Temperature: hotter near bottom, cooler near top
    float temp = flame * hMask * bottom;
    temp = clamp(temp * 1.3, 0.0, 1.0);

    // Add a bit of vertical gradient so flames look like rising tongues
    temp *= smoothstep(0.0, 0.15, y);

    vec3 col = palette(temp, mode);

    // Slight ambient glow at bottom
    col += palette(0.35, mode) * 0.08 * bottom;

    // Darken top edges
    col *= smoothstep(1.0, 0.6, y);

    fragColor = vec4(col, 1.0);
}
