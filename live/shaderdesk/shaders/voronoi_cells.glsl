// Voronoi Plasma
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = cell scale
// Mando: 2 = motion speed
// Mando: 3 = edge glow
// Mando: 4 = palette hue
// Descripcion: Animated Voronoi plasma with glowing edges and adjustable palette

const float PI = 3.14159265359;
const float TAU = PI * 2.0;

vec3 hash33(vec3 p) {
    p = fract(p * vec3(443.897, 441.423, 437.195));
    p += dot(p, p.yxz + 19.19);
    return fract(vec3(p.x * p.y, p.x * p.z, p.y * p.z) * p.zxy + p.yzx);
}

float voronoi(vec2 uv, float scale, float time) {
    vec2 g = floor(uv * scale);
    vec2 f = fract(uv * scale);

    float res = 1.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 lattice = vec2(float(i), float(j));
            vec3 h = hash33(vec3(g + lattice, time * 0.1));
            vec2 o = h.xy;
            vec2 r = lattice + o - f;
            float d = dot(r, r);
            res = min(res, d);
        }
    }
    return sqrt(res);
}

vec3 palette(float t, float hue) {
    t = mix(0.0, 1.0, t);
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);

    float hueShift = mix(-0.2, 0.2, hue);
    a += vec3(sin(hueShift + 0.0), sin(hueShift + 2.0), sin(hueShift + 4.0)) * 0.5;
    b += vec3(sin(hueShift + 1.0), sin(hueShift + 3.0), sin(hueShift + 5.0)) * 0.5;
    c += vec3(sin(hueShift + 2.0), sin(hueShift + 4.0), sin(hueShift + 6.0)) * 0.5;

    return a + b * cos(TAU * t) + c * cos(TAU * 3.0 * t) + d * t;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;

    float scale = mix(5.0, 20.0, mando1);
    float speed = mix(0.1, 2.0, mando2);
    float glow = mix(0.1, 0.5, mando3);
    float hue = mando4;

    vec2 motion = vec2(sin(iTime * speed * 0.5), cos(iTime * speed * 0.3));
    float d = voronoi(uv + motion, scale, iTime);

    vec3 col = palette(d, hue);
    float glowFactor = exp(-d / glow) * 0.5;
    col += glowFactor * vec3(1.0, 1.0, 1.0);

    fragColor = vec4(col, 1.0);
}
