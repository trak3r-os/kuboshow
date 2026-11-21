// Neon Ring Tunnel
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = speed (tunnel rush)
// Mando: 2 = ring density (spacing)
// Mando: 3 = spiral amount (camera drift)
// Mando: 4 = palette hue shift
// Descripcion: Nested glowing neon rings rush toward the camera in perspective with pulsing brightness and a drifting spiral.

const float PI = 3.14159265;

float hash(float x) {
    return fract(sin(x * 12.9898) * 43758.5453);
}

vec3 palette(float t, float hueShift) {
    // cheap cosine palette, no pow/exp
    float h = t + hueShift;
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.0, 0.33, 0.67);
    return a + b * cos(2.0 * PI * (c * h + d));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;

    float speed = mix(0.35, 1.6, mando1);
    float density = mix(0.55, 1.9, mando2);
    float spiral = mix(0.0, 1.4, mando3);
    float hueShift = mix(0.0, 1.0, mando4);

    float t = iTime * speed;

    // camera drift in a wide spiral
    float camAng = t * 0.35 + spiral * 1.2;
    vec2 camOffset = vec2(cos(camAng), sin(camAng)) * (0.12 + 0.10 * spiral);

    // perspective-ish radial coordinates
    vec2 p = uv - camOffset;
    float r = length(p);
    float ang = atan(p.y, p.x);

    // tunnel depth: rings rush toward camera
    float depth = 1.0 / (r + 0.15);
    float z = depth * density - t * 2.0;

    // ring phase
    float ringPhase = fract(z);
    float ringDist = abs(ringPhase - 0.5);

    // glowing ring band
    float band = smoothstep(0.42, 0.5, ringDist);
    float glow = smoothstep(0.5, 0.0, ringDist);
    glow = glow * glow;

    // beat-like pulsing brightness
    float pulse = 0.65 + 0.35 * sin(t * 3.2 + ang * 2.0);

    // polygonal modulation (cheap, no loops)
    float poly = 0.5 + 0.5 * cos(ang * 6.0 + t * 1.5);
    float poly2 = 0.5 + 0.5 * cos(ang * 10.0 - t * 2.1);

    // chromatic offset on edges
    float chroma = sin(ang * 3.0 + t * 1.3) * 0.06;

    // base ring color
    vec3 colA = palette(ringPhase + hueShift, hueShift);
    vec3 colB = palette(ringPhase + 0.35 + hueShift, hueShift);

    vec3 col = mix(colA, colB, poly * 0.6);
    col *= (band * 1.4 + glow * 0.9) * pulse;

    // inner core glow
    float core = smoothstep(0.55, 0.0, r);
    col += palette(0.15 + hueShift, hueShift) * core * 0.55;

    // chromatic fringe
    col += vec3(chroma, -chroma * 0.6, chroma * 1.2) * glow * 0.5;

    // subtle vignette
    float vig = smoothstep(1.1, 0.25, r);
    col *= vig;

    // faint star sparkle (cheap hash)
    float spark = hash(ang * 7.0 + t * 2.0);
    col += palette(spark + hueShift, hueShift) * spark * 0.08 * glow;

    // tone-ish clamp
    col = clamp(col, 0.0, 1.6);

    fragColor = vec4(col, 1.0);
}
