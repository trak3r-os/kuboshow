// Autor: Equipo de KuboShow Live
// Licencia: MIT
precision highp float;


void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = pix / iResolution.xy;
    float t = iTime * 0.35;
    vec2 q = uv;
    q.x += 0.18 * sin(uv.y * 6.0 + t * 1.1 + hue * 2.0);
    q.y += 0.14 * sin(uv.x * 5.0 - t * 0.9 + hue * 1.3);
    q.x += 0.07 * sin(q.y * 9.0 + t * 1.7);
    q.y += 0.06 * sin(q.x * 8.0 - t * 1.4);
    float f = sin(q.x * 7.0 + q.y * 5.0 + t * 1.2)
            + sin(q.x * 11.0 - q.y * 8.0 - t * 0.8)
            + sin(q.y * 13.0 + q.x * 3.0 + t * 1.6);
    f *= 0.5;
    float ridge = smoothstep(0.55, 0.95, abs(f));
    float vein = smoothstep(0.15, 0.55, abs(f));
    vec3 base = mix(vec3(0.10, 0.07, 0.16), vec3(0.22, 0.16, 0.30), uv.y);
    vec3 silver = vec3(0.78, 0.80, 0.86);
    vec3 rose = vec3(0.62, 0.34, 0.42);

    float lvl = clamp(level, 0.0, 1.0);
    vec3 col = base;
    col = mix(col, silver, ridge * (0.55 + 0.35 * lvl));
    col = mix(col, rose, vein * 0.25 * (0.4 + 0.6 * hue));
    col += silver * ridge * 0.25;
    float v = (1.0 - smoothstep(0.35, 1.15, length(uv - 0.5)));
    col *= 0.75 + 0.25 * v;

    color = vec4(col, 1.0);
}
