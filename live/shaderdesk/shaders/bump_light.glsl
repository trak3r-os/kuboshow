// Bump Mapping Plasma
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = light speed
// Mando: 2 = bump height
// Mando: 3 = light size
// Mando: 4 = colour shift
// Descripcion: A procedural plasma height field lit by two coloured point lights on Lissajous paths, with diffuse and specular bump shading.

const float PI = 3.14159265;

float height(vec2 p, float bump) {
    float h = 0.0;
    h += sin(p.x * 3.1 + p.y * 1.7);
    h += sin(p.x * 1.3 - p.y * 2.9 + 1.7);
    h += sin(p.x * 2.2 + p.y * 2.4 + 3.1);
    h = h * 0.5 + 0.5;
    return h * bump;
}

vec3 normalAt(vec2 p, float bump, float eps) {
    float hx = height(p + vec2(eps, 0.0), bump) - height(p - vec2(eps, 0.0), bump);
    float hy = height(p + vec2(0.0, eps), bump) - height(p - vec2(0.0, eps), bump);
    vec3 n = normalize(vec3(-hx / (2.0 * eps), -hy / (2.0 * eps), 1.0));
    return n;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 6.0 - 3.0;

    float speed = mix(0.3, 1.8, mando1);
    float bump = mix(0.25, 1.1, mando2);
    float lightSize = mix(0.15, 0.55, mando3);
    float hueShift = mix(-0.35, 0.35, mando4);

    float t = iTime * speed;

    // Lissajous light positions
    vec2 l1 = vec2(cos(t * 1.1) * 2.4, sin(t * 1.7) * 2.0);
    vec2 l2 = vec2(cos(t * 0.9 + 2.0) * 2.6, sin(t * 1.3 + 1.0) * 2.2);

    vec3 n = normalAt(p, bump, 0.02);

    // Light colours with hue shift
    vec3 c1 = vec3(1.0, 0.55 + hueShift * 0.4, 0.15);
    vec3 c2 = vec3(0.15, 0.85 + hueShift * 0.3, 1.0);

    // Light 1
    vec3 d1 = normalize(vec3(l1.x - p.x, l1.y - p.y, 1.2));
    float dist1 = length(vec2(l1.x - p.x, l1.y - p.y));
    float atten1 = 1.0 / (1.0 + dist1 * dist1 * lightSize * 4.0);
    float diff1 = max(dot(n, d1), 0.0);
    vec3 h1 = normalize(d1 + vec3(0.0, 0.0, 1.0));
    float spec1 = pow(max(dot(n, h1), 0.0), 32.0);

    // Light 2
    vec3 d2 = normalize(vec3(l2.x - p.x, l2.y - p.y, 1.2));
    float dist2 = length(vec2(l2.x - p.x, l2.y - p.y));
    float atten2 = 1.0 / (1.0 + dist2 * dist2 * lightSize * 4.0);
    float diff2 = max(dot(n, d2), 0.0);
    vec3 h2 = normalize(d2 + vec3(0.0, 0.0, 1.0));
    float spec2 = pow(max(dot(n, h2), 0.0), 32.0);

    // Base dark teal
    vec3 base = vec3(0.04, 0.10, 0.12);

    vec3 col = base;
    col += c1 * (diff1 * atten1 * 1.2 + spec1 * atten1 * 1.5);
    col += c2 * (diff2 * atten2 * 1.2 + spec2 * atten2 * 1.5);

    // Subtle rim from height
    float h = height(p, bump);
    col += vec3(0.05, 0.08, 0.10) * h;

    // Vignette
    float v = 1.0 - length(uv - 0.5) * 1.2;
    col *= clamp(v, 0.0, 1.0);

    fragColor = vec4(col, 1.0);
}
