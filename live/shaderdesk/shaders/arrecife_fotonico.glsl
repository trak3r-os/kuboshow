// Autor: Equipo de KuboShow Live
// Licencia: MIT
precision highp float;

void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float t = iTime * 0.3;
    float hueShift = hue * 0.8;
    float intensity = 0.4 + level * 0.9;

    vec3 col = vec3(0.01, 0.02, 0.06);

    for (int i = 1; i <= 3; i++) {
        float fi = float(i);
        vec2 p = uv * (2.0 + fi) + vec2(t * 0.3 * fi, -t * 0.2 * fi);
        float v = sin(p.x * 3.0 + t) * cos(p.y * 3.5 - t * 0.7) + sin((p.x + p.y) * 2.0 + t * 0.5);
        v = abs(v) / 3.0;

        float ridge = smoothstep(0.1, 0.4, v) * (1.0 - smoothstep(0.4, 0.7, v));
        float cellMask = smoothstep(0.3, 0.6, v);

        vec3 aqua = vec3(0.1, 0.8, 0.9);
        vec3 cobalt = vec3(0.1, 0.2, 0.9);
        vec3 magenta = vec3(0.9, 0.1, 0.7);

        float h = fract(hueShift + fi * 0.33);
        vec3 cellCol = mix(mix(aqua, cobalt, h), magenta, fract(h * 2.0));

        col += ridge * cellCol * intensity * 0.6;
        col += cellMask * vec3(0.05, 0.1, 0.15) * intensity;
    }

    float depthFade = (1.0 - smoothstep(0.3, 1.2, length(uv)));
    col *= depthFade;

    col = clamp(col, 0.0, 1.4);
    color = vec4(col, 1.0);
}
