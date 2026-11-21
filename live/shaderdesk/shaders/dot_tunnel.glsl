// Dot Tunnel
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = speed
// Mando: 2 = dots per ring
// Mando: 3 = twist
// Mando: 4 = palette hue
// Descripcion: A perspective tunnel of bold concentric dot rings flying toward the viewer, swaying on a Lissajous path and twisting with depth.

const float PI = 3.14159265;

vec3 palette(float t, float hue) {
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.0, 0.33, 0.67);
    float x = t * PI * 2.0 + hue * PI * 2.0;
    return a + b * cos(c * x + d * PI);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - iResolution.xy * 0.5) / iResolution.y;

    float speed = mix(0.35, 1.6, mando1);
    float dotsPerRing = mix(10.0, 28.0, mando2);
    float twist = mix(0.0, 2.4, mando3);
    float hue = mix(0.0, 1.0, mando4);

    float t = iTime * speed;

    vec2 sway = vec2(
        sin(t * 0.7) * 0.16 + sin(t * 1.3) * 0.05,
        cos(t * 0.9) * 0.14 + cos(t * 1.7) * 0.04
    );
    vec2 p = uv - sway;

    float r = length(p);
    float ang = atan(p.y, p.x);

    float depth = 1.0 / (r + 0.08);
    float ringPhase = depth * 1.6 - t * 2.2;

    float twistedAng = ang + depth * twist * 0.35;

    float ringIdx = floor(ringPhase);
    float fracRing = fract(ringPhase);

    float dotCount = dotsPerRing;
    float dotAng = twistedAng * dotCount / (PI * 2.0) + ringIdx * 0.37;
    float dotFrac = fract(dotAng);
    float dDot = min(dotFrac, 1.0 - dotFrac);
    float dRing = abs(fracRing - 0.5);

    // Bold round dots
    float spot = smoothstep(0.30, 0.05, dDot) * smoothstep(0.34, 0.05, dRing);

    // Fog: brighter in distance
    float fog = clamp(1.0 - r * 1.3, 0.0, 1.0);
    fog = smoothstep(0.0, 1.0, fog);

    vec3 col = palette(depth * 0.25 + ringIdx * 0.05, hue);
    col *= spot * (0.55 + 0.45 * fog);

    // Glow halo
    float glow = smoothstep(0.55, 0.0, dDot) * smoothstep(0.6, 0.0, dRing);
    col += palette(depth * 0.2 + 0.3, hue) * glow * fog * 0.35;

    // Dark background with subtle radial gradient
    float bg = smoothstep(1.3, 0.15, r);
    col += vec3(0.03, 0.04, 0.08) * bg;

    fragColor = vec4(col, 1.0);
}
