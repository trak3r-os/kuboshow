// Rotozoomer Tunnel
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = zoom speed
// Mando: 2 = rotation speed
// Mando: 3 = tunnel amount
// Mando: 4 = palette shift
// Descripcion: A checkerboard and stripes texture swirls in a tunnel-like distortion

const float PI = 3.14159265359;

vec3 palette(float t) {
    t += mando4 * 2.0;
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);
    return a + b*cos(6.28318*(c*t+d));
}

float checker(vec2 uv) {
    return mod(floor(uv.x) + floor(uv.y), 2.0);
}

float stripes(vec2 uv) {
    return mod(floor(uv.x * 2.0 + uv.y * 2.0), 2.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;

    // Time-based transformations
    float zoom = mix(0.5, 2.0, mando1);
    float rot = iTime * mix(0.1, 0.5, mando2);
    float tunnel = mix(0.0, 1.0, mando3);

    // Polar coordinates for tunnel effect
    vec2 p = uv;
    float r = length(p);
    float a = atan(p.y, p.x);

    // Apply tunnel distortion
    float t = iTime * 0.3;
    float distort = mix(1.0, 1.0 + 0.5 * sin(t + r * 5.0), tunnel);
    a += distort * 0.1 * sin(t + r * 3.0);

    // Convert back to Cartesian
    p = r * vec2(cos(a), sin(a));

    // Apply rotozoomer
    float s = sin(rot);
    float c = cos(rot);
    p = vec2(p.x * c - p.y * s, p.x * s + p.y * c) * zoom;

    // Texture generation
    float tex = mix(checker(p), stripes(p), 0.5);
    tex = smoothstep(0.3, 0.7, tex);

    // Color
    vec3 col = palette(tex + iTime * 0.1);

    fragColor = vec4(col, 1.0);
}
