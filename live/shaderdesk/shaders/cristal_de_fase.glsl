// Autor: Equipo de KuboShow Live
// Licencia: MIT
precision highp float;

void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float t = iTime * 0.25;
    float hueShift = hue * 0.7;
    float intensity = 0.5 + level * 0.8;

    vec2 grid = floor(uv * 6.0);
    vec2 local = fract(uv * 6.0) - 0.5;

    float facetId = grid.x * 7.13 + grid.y * 3.71;
    float phase = sin(facetId + t) * 0.5 + 0.5;

    vec3 lavender = vec3(0.6, 0.4, 0.9);
    vec3 amber = vec3(1.0, 0.7, 0.2);
    vec3 baseCol = mix(lavender, amber, fract(hueShift + phase * 0.5));

    float spec = pow(max(0.0, 1.0 - length(local)), 3.0) * (0.5 + phase * 0.5);
    vec3 col = baseCol * spec * intensity;

    float gap = smoothstep(0.45, 0.48, abs(local.x)) + smoothstep(0.45, 0.48, abs(local.y));
    col *= 1.0 - gap * 0.7;

    col += vec3(0.9, 0.95, 1.0) * spec * spec * 0.3 * intensity;

    col = clamp(col, 0.0, 1.3);
    color = vec4(col, 1.0);
}
