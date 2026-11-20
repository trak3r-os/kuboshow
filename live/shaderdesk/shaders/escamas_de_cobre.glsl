// Autor: Equipo de KuboShow Live
// Licencia: MIT
void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float t = iTime * 0.32;
    float hueShift = hue * 6.2831853;
    float levelAmt = clamp(level, 0.0, 1.5);

    vec3 dark = vec3(0.08, 0.05, 0.04);
    vec3 copper = vec3(0.95, 0.55, 0.28);
    vec3 hot = vec3(1.0, 0.78, 0.42);

    float scaleX = uv.x * 6.0 + sin(uv.y * 2.2 + t * 0.8) * 0.25;
    float scaleY = uv.y * 5.2 + cos(uv.x * 1.8 - t * 0.6) * 0.22;
    float cell = fract(scaleX) + fract(scaleY);
    float edge = smoothstep(0.0, 0.08, abs(cell - 1.0)) * (1.0 - smoothstep(0.10, 0.18, abs(cell - 1.0)));

    float stagger = sin(scaleX * 3.14159 + scaleY * 2.7 + t * 1.2 + hueShift) * 0.5 + 0.5;
    vec3 col = dark;
    col += copper * (0.35 + stagger * 0.25);
    col += hot * edge * (0.55 + 0.25 * sin(t * 1.5 + uv.x * 3.0));
    col += copper * edge * 0.30;

    float rim = smoothstep(0.0, 0.05, abs(fract(scaleX) - 0.5)) * (1.0 - smoothstep(0.04, 0.10, abs(fract(scaleX) - 0.5)));
    col += hot * rim * 0.18 * levelAmt;

    col *= 1.0 + edge * 0.35 * levelAmt;
    col = clamp(col, 0.0, 1.0);
    color = vec4(col, 1.0);
}
