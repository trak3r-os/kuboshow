// Twister Ribbon
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = twist intensity
// Mando: 2 = rotation speed
// Mando: 3 = ribbon width
// Mando: 4 = color shift
// Descripcion: A high-contrast, vibrant twisting ribbon with sharp edges and dynamic color changes

const float PI = 3.14159265359;
const int MAX_STEPS = 32;

vec3 palette(float t, float shift) {
    t = fract(t + shift * 0.5);
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);
    return a + b*cos(6.28318*(c*t+d));
}

float sdBoxFrame(vec3 p, vec3 b, float e) {
    p = abs(p) - b;
    vec3 q = abs(p + e) - e;
    return min(min(
        length(max(vec3(p.x, q.y, q.z), 0.0)) + min(max(p.x, max(q.y, q.z)), 0.0),
        length(max(vec3(q.x, p.y, q.z), 0.0)) + min(max(q.x, max(p.y, q.z)), 0.0)),
        length(max(vec3(q.x, q.y, p.z), 0.0)) + min(max(q.x, max(q.y, p.z)), 0.0));
}

float map(vec3 p, float twist, float width) {
    float y = p.y;
    float angle = twist * y * 2.0 + iTime * 0.5;
    float s = sin(angle), c = cos(angle);
    vec3 q = vec3(c*p.x - s*p.z, p.y, s*p.x + c*p.z);
    return sdBoxFrame(q, vec3(width, 0.05, width), 0.05);
}

vec3 normal(vec3 p, float twist, float width) {
    float e = 0.02;
    vec3 grad = vec3(
        map(p + vec3(e, 0, 0), twist, width) - map(p - vec3(e, 0, 0), twist, width),
        map(p + vec3(0, e, 0), twist, width) - map(p - vec3(0, e, 0), twist, width),
        map(p + vec3(0, 0, e), twist, width) - map(p - vec3(0, 0, e), twist, width)
    );
    return normalize(grad);
}

vec3 rayDirection(vec2 uv, vec3 ro) {
    vec3 rd = normalize(vec3(uv, 1.0));
    float aspect = iResolution.x / iResolution.y;
    rd.xy *= aspect;
    return rd;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    vec3 col = vec3(0.1, 0.1, 0.2) + 0.3 * uv.y;

    float twist = mix(0.3, 1.5, mando1);
    float speed = mix(0.3, 3.0, mando2);
    float width = mix(0.2, 0.8, mando3);
    float shift = mix(0.0, 1.0, mando4);

    vec3 ro = vec3(0.0, 0.0, -4.0);
    vec3 rd = rayDirection(uv, ro);

    float t = 0.0;
    for(int i = 0; i < MAX_STEPS; i++) {
        vec3 p = ro + rd * t;
        float d = map(p, twist * speed, width);
        t += d * 0.7;
        if(d < 0.001 || t > 20.0) break;
    }

    if(t < 20.0) {
        vec3 p = ro + rd * t;
        vec3 n = normal(p, twist * speed, width);
        float y = p.y;
        vec3 light = normalize(vec3(1.0, 1.0, -1.0));
        float diff = max(dot(n, light), 0.0);
        vec3 faceColor = palette(y * 0.4 + iTime * 0.4, shift);
        col = mix(col, faceColor, diff * 0.9 + 0.1);
        col += 0.5 * pow(diff, 8.0) * faceColor;
    }

    // Add stronger background contrast
    col += 0.2 * sin(uv.x * 15.0 + iTime * 0.7) * cos(uv.y * 8.0 + iTime * 0.5);

    // Add glow effect
    float glow = length(uv) * 0.5;
    col += 0.3 * (1.0 - glow) * vec3(0.3, 0.5, 0.8);

    fragColor = vec4(col, 1.0);
}
