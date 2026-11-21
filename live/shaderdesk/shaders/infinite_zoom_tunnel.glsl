// Vector Tunnel
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = rotation twist
// Mando: 2 = speed
// Mando: 3 = polygon sides (3..8)
// Mando: 4 = palette shift
// Descripcion: Nested rotating polygon outlines with neon glow and depth zoom

const float PI = 3.14159265359;
const int MAX_ITER = 32;

vec3 hsv2rgb(vec3 c) {
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float time = iTime * mix(0.2, 2.0, mando2);

    // Polygon sides (3..8)
    float sides = floor(mix(3.0, 8.0, mando3));
    float angleStep = 2.0 * PI / sides;

    // Rotation twist
    float twist = mix(0.0, 0.5, mando1);

    // Palette shift
    float hueShift = mix(0.0, 1.0, mando4);

    vec3 col = vec3(0.0);
    float depth = 0.0;

    for (int i = 0; i < MAX_ITER; i++) {
        float t = float(i) / float(MAX_ITER);
        float ringDist = 1.0 - t;
        float ringSize = 0.05 + 0.05 * sin(t * 10.0 + time * 0.5);

        // Ring position
        float ringAngle = time * 0.3 + t * twist;
        vec2 ringPos = vec2(cos(ringAngle), sin(ringAngle)) * ringDist;

        // Polygon outline
        float d = 100.0;
        for (int j = 0; j < int(sides); j++) {
            float a = float(j) * angleStep + ringAngle;
            vec2 p = vec2(cos(a), sin(a)) * ringSize;
            d = min(d, length(uv - ringPos - p));
        }

        // Depth zoom effect
        float zoom = mix(1.0, 0.1, t);
        d *= zoom;

        // Neon glow
        float glow = exp(-d * 50.0) * (0.5 + 0.5 * sin(time * 2.0 + t * 10.0));
        vec3 ringCol = hsv2rgb(vec3(
            fract(hueShift + t * 0.3 + time * 0.1),
            0.8,
            0.8
        ));

        col += ringCol * glow;
        depth += glow;
    }

    // Final color with glow
    col = pow(col, vec3(0.4545)) * 1.2;
    col = clamp(col, 0.0, 1.0);

    fragColor = vec4(col, 1.0);
}
