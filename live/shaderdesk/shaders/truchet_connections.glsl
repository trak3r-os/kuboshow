// Autor: KuboShow Live
// Licencia: MIT
// Mando: N = truchet_loop

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;

    float density = 6.0 + mando1 * 14.0;
    float rotAmp = 0.10 + mando2 * 0.6;
    float balance = 0.3 + mando3 * 0.7;
    float contrast = 0.15 + mando4 * 0.6;

    // Exact repeat over 8 s: t in [0, 2*pi)
    float t = iTime * (6.2831853 / 8.0);

    // Seeded Truchet tiling
    vec2 cell = floor(p * density);
    vec2 f = fract(p * density) - 0.5;

    float seed = fract(sin(dot(cell, vec2(12.9898, 78.233))) * 43758.5453);
    float flip = step(0.5, seed);

    // Two arcs per cell, connected across edges
    vec2 a = f;
    vec2 b = f - vec2(flip * 1.0 - 0.5, 0.0);
    float r1 = length(a);
    float r2 = length(b);

    float aa = fwidth(r1) * 1.0 + 0.02;
    float arc1 = smoothstep(0.5 - aa, 0.5 + aa, r1);
    float arc2 = smoothstep(0.5 - aa, 0.5 + aa, r2);

    // Loopable rotation of the tiling
    float ang = rotAmp * sin(t);
    vec2 q = vec2(cos(ang) * p.x - sin(ang) * p.y, sin(ang) * p.x + cos(ang) * p.y);
    float loopMask = 0.5 + 0.5 * cos(t);

    float m = mix(arc1, arc2, balance) * loopMask;
    float band = smoothstep(-aa, aa, m);

    vec3 col = mix(vec3(0.16, 0.20, 0.26), vec3(0.72, 0.68, 0.55), band * contrast);
    col += vec3(0.05, 0.08, 0.12) * (1.0 - band) * contrast;
    fragColor = vec4(col, 1.0);
}
