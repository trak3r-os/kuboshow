// Hyperspace Starfield
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = warp speed
// Mando: 2 = streak length
// Mando: 3 = star density
// Mando: 4 = colour shift
// Descripcion: A polar-coordinate hyperspace starfield with layered parallax, radial streaks and a blue-to-magenta tint.

const float TAU = 6.28318530718;

float hash11(float x) {
    return fract(sin(x * 127.1 + 311.7) * 43758.5453);
}

float hash21(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    float r = length(uv);
    float a = atan(uv.y, uv.x);

    float speed = mix(0.35, 2.4, mando1);
    float streakLen = mix(0.05, 0.55, mando2);
    float density = mix(0.35, 1.0, mando3);
    float hueShift = mix(0.0, 1.0, mando4);

    vec3 col = vec3(0.0);

    // 4 layers with parallax
    for (int layer = 0; layer < 4; layer++) {
        float lf = float(layer);
        float N = mix(28.0, 90.0, density) * (1.0 + lf * 0.35);
        float layerSpeed = speed * (1.0 + lf * 0.55);
        float layerBright = 1.0 - lf * 0.18;

        // sector index
        float sectorF = floor((a / TAU + 0.5) * N);
        float sectorCenter = (sectorF / N - 0.5) * TAU;

        // hash per sector+layer
        float h1 = hash11(sectorF + lf * 17.0);
        float h2 = hash11(sectorF * 3.1 + lf * 41.0 + 7.0);

        // star angular offset within sector
        float angOffset = (h1 - 0.5) * (TAU / N) * 0.85;
        float starAngle = sectorCenter + angOffset;

        // depth phase
        float phase = h2;
        float z = fract(phase + iTime * layerSpeed);
        // avoid z near 0 causing tiny stars
        z = 0.15 + 0.85 * z;

        // star radius from centre (parallax: outer layers slightly bigger)
        float R = pow(z, 2.0) * (0.85 + lf * 0.08);

        // angular distance to star
        float da = a - starAngle;
        // wrap to [-pi, pi]
        da = mod(da + TAU * 0.5, TAU) - TAU * 0.5;

        // angular gaussian width shrinks with depth
        float angWidth = (TAU / N) * (0.35 + 0.25 * z);
        float angFall = exp(-(da * da) / (angWidth * angWidth));

        // radial streak: from R - streakLen*z to R
        float rStart = R - streakLen * z;
        float radialFall = smoothstep(rStart, R, r) * (1.0 - smoothstep(R, R + 0.02, r));
        // fade with depth (far stars dimmer)
        float depthFade = smoothstep(0.0, 1.0, z) * (1.0 - z * 0.35);

        float star = angFall * radialFall * depthFade * layerBright;

        // colour tint: blue-white to magenta
        float tint = mix(0.55, 1.0, hueShift);
        vec3 starCol = mix(vec3(0.65, 0.85, 1.0), vec3(1.0, 0.45, 0.85), tint * (0.4 + 0.6 * h1));
        // slight variation per layer
        starCol = mix(starCol, vec3(1.0, 0.9, 1.0), lf * 0.15);

        col += starCol * star;
    }

    // subtle vignette-free glow at centre
    float centreGlow = smoothstep(0.35, 0.0, r) * 0.06;
    col += vec3(0.4, 0.6, 1.0) * centreGlow;

    // clamp and output opaque
    col = clamp(col, 0.0, 1.5);
    fragColor = vec4(col, 1.0);
}
