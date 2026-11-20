// Autor: Equipo de KuboShow Live
// Licencia: MIT
void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float t = iTime * 0.35;
    float hueShift = hue * 6.2831853;
    float levelAmt = clamp(level, 0.0, 1.5);

    vec3 navy = vec3(0.035, 0.055, 0.11);
    vec3 cyan = vec3(0.18, 0.85, 1.0);
    vec3 amber = vec3(1.0, 0.62, 0.22);

    float ribbonA = sin(uv.x * 2.4 + uv.y * 1.7 + t * 1.4 + hueShift) * 0.5 + 0.5;
    float ribbonB = cos(uv.x * 3.1 - uv.y * 2.2 - t * 1.1 + hueShift * 0.7) * 0.5 + 0.5;
    float ribbonC = sin(uv.y * 4.2 + uv.x * 1.3 + t * 0.9 - hueShift * 0.4) * 0.5 + 0.5;

    float bandA = smoothstep(0.42, 0.58, ribbonA) * (1.0 - smoothstep(0.48, 0.62, ribbonA));
    float bandB = smoothstep(0.38, 0.55, ribbonB) * (1.0 - smoothstep(0.50, 0.66, ribbonB));
    float bandC = smoothstep(0.44, 0.60, ribbonC) * (1.0 - smoothstep(0.50, 0.64, ribbonC));

    float glow = bandA * 1.2 + bandB * 0.9 + bandC * 0.7;
    vec3 col = navy;
    col += cyan * bandA * (0.55 + 0.35 * sin(t + uv.x * 3.0));
    col += amber * bandB * (0.45 + 0.30 * cos(t * 1.2 + uv.y * 2.5));
    col += mix(cyan, amber, 0.5) * bandC * 0.35;

    float accent = smoothstep(0.0, 0.08, abs(uv.x + uv.y * 0.6 - sin(t * 0.8) * 0.25));
    col += vec3(0.9, 0.55, 0.25) * accent * 0.12 * levelAmt;

    col *= 1.0 + glow * 0.35 * levelAmt;
    col = clamp(col, 0.0, 1.0);
    color = vec4(col, 1.0);
}
