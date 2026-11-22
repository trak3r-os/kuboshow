// Autor: KuboShow Live
// Licencia: MIT
// Mando: N = layer_particles
//! iChannel1 = ninguno

uniform float mask_strength;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

vec2 hash22(vec2 p) {
    float n = hash21(p);
    return vec2(n, hash21(p + n));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    p.x *= iResolution.x / iResolution.y;
    float t = iTime;

    // Controls
    float density = 4.0 + mando1 * 8.0;       // Particle density
    float drift   = 0.1 + mando2 * 0.5;       // Drift speed
    float dotSize = 0.01 + mando3 * 0.03;     // Dot size
    float audioIn = 0.2 + mando4 * 1.5;       // Audio influence


    // Audio uniforms (predeclared)
    float band   = iBand1;
    float onset  = iOnset1;

    // Deterministic lattice
    float grid = density;
    vec2 cell = floor(p * grid);

    // Particle position within cell (deterministic)
    vec2 rnd = hash22(cell);
    vec2 center = (cell + mix(vec2(0.34), vec2(0.66), rnd)) / grid;

    // Drift movement
    float phase = t * drift;
    vec2 offset = vec2(
        sin(phase + rnd.x * 6.28318) * 0.5,
        cos(phase + rnd.y * 6.28318) * 0.5
    ) * (0.24 + min(1.0, audioIn * band) * 0.42) / grid;

    vec2 pos = center + offset;

    // Distance to particle
    float dist = length(p - pos);

    // Soft edge
    float soft = 1.0 - smoothstep(dotSize * 0.5, dotSize, dist);

    // Opacity with audio influence
    float alpha = soft * level * (0.5 + onset * audioIn * 0.5);

    // Hue to RGB (simple HSV to RGB)
    vec3 hsl = vec3(hue + rnd.x * 0.1, 0.7, 0.6);
    float h = fract(hsl.x) * 6.0;
    float c = hsl.z * hsl.y;
    float x = c * (1.0 - abs(mod(h, 2.0) - 1.0));
    vec3 rgb = vec3(0.0);
    if (h < 1.0) rgb = vec3(c, x, 0.0);
    else if (h < 2.0) rgb = vec3(x, c, 0.0);
    else if (h < 3.0) rgb = vec3(0.0, c, x);
    else if (h < 4.0) rgb = vec3(0.0, x, c);
    else if (h < 5.0) rgb = vec3(x, 0.0, c);
    else rgb = vec3(c, 0.0, x);
    rgb += hsl.z - hsl.y * 0.5;

    // Mask influence
    float mask = 1.0;
    if (mask_strength > 0.0) {
        float m = texture(iChannel1, uv).r;
        mask = mix(1.0, m, mask_strength);
    }

    // Final color with transparent background
    fragColor = vec4(rgb, alpha * mask);
}
