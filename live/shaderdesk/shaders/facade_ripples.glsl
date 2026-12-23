// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Ripples
// Mando: 1 = Ring spacing
// Mando: 2 = Speed
// Mando: 3 = Sharpness
// Mando: 4 = Gold
// Light on water: rings leave each window and door and travel outwards over the wall. Where they cross they
// interfere in bright caustic knots.
//! iChannel0 = contours

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    float d = contourDistance(uv);

    // Inside the zones: black, other content is projected there.
    if (d < 0.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    float t = iTime * (0.3 + 1.7 * mando2);
    float spacing = mix(110.0, 34.0, mando1);

    // Three trains of rings: the second and third come from the outlines seen from slowly circling points.
    float turn = iTime * 0.17;
    vec2 uv1 = uv + vec2(cos(turn) / aspect, sin(turn)) * 0.022;
    vec2 uv2 = uv + vec2(cos(2.1 - turn * 0.7) / aspect, sin(2.1 - turn * 0.7)) * 0.032;

    float d1 = contourDistance(uv1);
    float d2 = contourDistance(uv2);

    // Every zone keeps the same beat, so the rings meet without a seam.
    float ph0 = d * spacing - t * 3.0;
    float ph1 = d1 * spacing - t * 3.5;
    float ph2 = d2 * spacing - t * 2.6;

    float w0 = sin(ph0);
    float w1 = sin(ph1);
    float w2 = sin(ph2);

    // iOnset1 launches a strong extra ring from every zone.
    float onset = iOnset1 * (0.3 + 0.4 * iBand1);
    w0 += onset * sin(d * spacing * 0.5 - t * 5.0);

    // Combine: where waves of neighbouring zones align, bright caustic knots appear.
    float wave = (w0 + w1 + w2) * 0.3333;

    // Shape: crisp bright crests, black troughs.
    float sharp = mix(1.5, 5.0, mando3);
    float v = pow(clamp(wave * 0.5 + 0.5, 0.0, 1.0), sharp);

    // Slope of the combined wave for a fresnel-like sheen on the rising side of crests.
    float slope = (cos(ph0) + cos(ph1) + cos(ph2)) * 0.3333;
    float sheen = pow(max(slope, 0.0), 3.0) * v;

    // Palette: deep blue -> turquoise -> white, gold on the crests.
    vec3 colDeep = vec3(0.005, 0.02, 0.12);
    vec3 colTurq = vec3(0.0, 0.45, 0.50);
    vec3 colWhite = vec3(0.85, 0.95, 1.0);
    vec3 colGold = vec3(1.0, 0.70, 0.20);

    vec3 color = mix(colDeep, colTurq, smoothstep(0.0, 0.45, v));
    color = mix(color, colWhite, smoothstep(0.45, 0.85, v));
    color += colGold * pow(v, 4.0) * mando4 * 1.5;
    color += mix(colTurq, colWhite, 0.5) * sheen * 0.6;

    // Rings emerge from the contour edge.
    color *= smoothstep(0.0, 0.008, d);

    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
