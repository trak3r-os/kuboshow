void mainImage(out vec4 c, in vec2 pixel)
{
    vec2 uv = (pixel - 0.5 * iResolution.xy) / iResolution.y;
    float time = iTime * 0.5;

    // Radial pattern
    float angle = atan(uv.y, uv.x);
    float radius = length(uv) * 2.0;

    // Stained-glass cells
    vec2 cellId = floor(uv * 10.0 + vec2(sin(time), cos(time * 0.7)));
    float cellHash = fract(sin(dot(cellId, vec2(12.9898, 78.233))) * 43758.5453);
    float cellValue = fract(cellHash * 10.0 + time * 0.3);

    // Neon glow
    float glow = smoothstep(0.4, 0.5, sin(radius * 10.0 - time * 3.0) * 0.5 + 0.5);
    glow += smoothstep(0.3, 0.7, sin(angle * 12.0 + time * 2.0) * 0.5 + 0.5) * 0.5;
    glow *= smoothstep(0.0, 0.1, cellValue);

    // Hue application
    float hueShift = hue * 6.28318;
    vec3 color = 0.5 + 0.5 * cos(hueShift + vec3(0.0, 2.0, 4.0) + cellValue * 3.0);

    // Level adjustment
    color = pow(color, vec3(1.0 / level));

    // Combine
    c = vec4(color * glow, 1.0);
}
