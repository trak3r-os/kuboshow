// Autor: KuboShow Live
// Licencia: MIT
// Mando: N = terrain_loops

float heightField(vec2 p, float t) {
    float w = sin(p.x * 1.7 + t * 0.5) * cos(p.y * 1.3 - t * 0.4);
    float h = sin(p.x * 2.3 - p.y * 1.9 + t) * 0.5 + w * 0.5;
    return h;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;

    float spacing = 0.15 + mando1 * 0.35;
    float scale = 1.0 + mando2 * 2.5;
    float height = 0.4 + mando3 * 1.2;
    float interference = 0.3 + mando4 * 1.0;

    float t = iTime * (6.2831853 / 8.0);
    vec2 q = p * scale;
    float h = heightField(q, t) * height;
    float h2 = heightField(q * 1.7 + vec2(0.3, -0.2), t * 1.3) * interference;
    float total = h + h2;

    float contour = total / spacing;
    float s = sin(contour * 3.14159);
    float aa = fwidth(contour) * 1.2 + 0.015;
    float line = smoothstep(-aa, aa, s);

    vec3 base = mix(vec3(0.06, 0.14, 0.18), vec3(0.55, 0.75, 0.45), 0.5 + 0.5 * total);
    vec3 col = mix(base, vec3(0.95, 0.85, 0.55), line);
    col += vec3(0.1, 0.2, 0.25) * (1.0 - line) * (0.4 + 0.6 * sin(total * 3.0));
    fragColor = vec4(col, 1.0);
}
