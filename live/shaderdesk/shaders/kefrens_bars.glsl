// Kefrens Bars
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = wave frequency
// Mando: 2 = speed
// Mando: 3 = ribbon width
// Mando: 4 = palette shift
// Descripcion: Twisting colour ribbons formed by overlapping vertical stripes

const float PI = 3.14159265359;

vec3 palette(float t) {
    t = mix(0.0, 2.0, mando4);
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);
    return a + b*cos(6.28318*(c*t+d));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    p.x *= iResolution.x / iResolution.y;

    float time = iTime * mix(0.1, 2.0, mando2);
    float freq = mix(0.5, 4.0, mando1);
    float width = mix(0.01, 0.1, mando3);

    float y = fragCoord.y / iResolution.y;
    float x = 0.0;

    // Sum of sines for the line position
    for (int i = 1; i <= 8; i++) {
        float fi = float(i);
        x += sin(fi * y * 10.0 + time * fi * 0.5) * (1.0 / fi);
    }

    x = 0.5 + 0.5 * x * freq;
    x = fract(x);

    // Draw the line
    float d = abs(p.x - x) / width;
    d = smoothstep(0.0, 1.0, d);

    vec3 col = palette(y + time * 0.1);
    fragColor = vec4(col * d, 1.0);
}
