// Autor: Equipo de KuboShow Live
// Licencia: MIT
precision highp float;

void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float r = length(uv);
    float a = atan(uv.y, uv.x + 1e-6);
    float t = iTime * 0.4;

    float hueShift = hue * 0.6;
    float intensity = 0.5 + level * 0.8;

    vec3 col = vec3(0.02, 0.03, 0.05);

    for (int i = 1; i <= 4; i++) {
        float fi = float(i);
        float ringR = fi * 0.12;
        float ringW = 0.015 + level * 0.01;
        float ringMask = smoothstep(ringR - ringW, ringR + ringW, r) - smoothstep(ringR + ringW, ringR + ringW * 2.0, r);

        float segs = 24.0 + fi * 8.0;
        float ang = a * segs / 6.28318;
        float seg = fract(ang + t * (i % 2 == 0 ? 1.0 : -1.0) * 0.5);
        float tickMask = smoothstep(0.4, 0.5, seg) * (1.0 - smoothstep(0.5, 0.6, seg));

        vec3 cyan = vec3(0.2, 0.9, 1.0);
        vec3 yellow = vec3(1.0, 0.9, 0.2);
        vec3 tickCol = mix(cyan, yellow, fract(hueShift + fi * 0.25));

        col += tickMask * ringMask * tickCol * intensity * (1.0 - r * 0.5);
    }

    float centerGlow = (1.0 - smoothstep(0.0, 0.15, r)) * 0.3;
    col += vec3(0.3, 0.8, 1.0) * centerGlow * intensity;

    col = clamp(col, 0.0, 1.5);
    color = vec4(col, 1.0);
}
