// Autor: Equipo de KuboShow Live
// Licencia: MIT
precision highp float;


void mainImage(out vec4 color, in vec2 pix) {
    vec2 uv = pix / iResolution.xy;
    float t = iTime * 0.25;
    vec3 bg = mix(vec3(0.04, 0.05, 0.14), vec3(0.08, 0.10, 0.22), uv.y);
    float y1 = 0.62 + 0.10 * sin(uv.x * 3.2 + t * 1.1 + hue * 1.5);
    float y2 = 0.48 + 0.12 * sin(uv.x * 2.4 - t * 0.8 + hue * 2.2);
    float y3 = 0.34 + 0.09 * sin(uv.x * 4.1 + t * 1.4 - hue * 1.1);

    float band1 = (1.0 - smoothstep(0.0, 0.06, abs(uv.y - y1)));
    float band2 = (1.0 - smoothstep(0.0, 0.07, abs(uv.y - y2)));
    float band3 = (1.0 - smoothstep(0.0, 0.05, abs(uv.y - y3)));
    float rays = 0.5 + 0.5 * sin(uv.x * 22.0 + t * 2.0);
    rays *= (1.0 - smoothstep(0.2, 1.0, uv.y));
    rays *= smoothstep(0.0, 0.35, uv.y);

    vec3 teal = vec3(0.10, 0.55, 0.55);
    vec3 blue = vec3(0.18, 0.35, 0.75);
    vec3 purple = vec3(0.45, 0.22, 0.65);

    float lvl = clamp(level, 0.0, 1.0);
    vec3 col = bg;
    col += teal * band1 * (0.55 + 0.35 * lvl);
    col += blue * band2 * (0.45 + 0.35 * lvl);
    col += purple * band3 * (0.40 + 0.30 * lvl);
    col += vec3(0.55, 0.75, 0.85) * rays * 0.18 * (0.5 + 0.5 * hue);
    float glow = (1.0 - smoothstep(0.4, 1.0, uv.y)) * smoothstep(0.0, 0.6, uv.x);
    col += vec3(0.20, 0.40, 0.55) * glow * 0.15;

    color = vec4(col, 1.0);
}
