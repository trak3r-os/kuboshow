// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Relief
// Mando: 1 = Depth
// Mando: 2 = Light height
// Mando: 3 = Surface
// Mando: 4 = Warmth
// The wall turns into stone and every zone into a deep opening: a lamp travels along the wall and the edges of the
// zones catch its light and throw long shadows.
//! iChannel0 = contours


float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
               mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// Height of the wall: stone blocks, and a raised frame around every zone.
float wall(vec2 p, float d) {
    vec2 block = p * vec2(5.0, 10.0);
    block.x += 0.5 * mod(floor(block.y), 2.0);
    vec2 edge = min(fract(block), 1.0 - fract(block)) / vec2(5.0, 10.0);
    float joint = smoothstep(0.0, 0.006, min(edge.x, edge.y));
    float stone = joint * (0.6 + 0.4 * hash(floor(block))) + 0.35 * noise(p * 26.0);
    float frame = smoothstep(0.045, 0.036, d);
    return mix(stone * mando3, 1.6 + 0.12 * noise(p * 40.0), frame);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);

    float t = iTime * 0.35;
    vec3 lamp = vec3(aspect * (0.5 + 0.62 * sin(t)), 0.55 + 0.4 * sin(t * 1.7 + 1.0), 0.16 + 0.5 * mando2);
    float e = 1.5 / iResolution.y;
    float h = wall(p, d);
    vec3 normal = normalize(vec3(h - wall(p + vec2(e, 0.0), contourDistance(uv + vec2(e / aspect, 0.0))),
                                 h - wall(p + vec2(0.0, e), contourDistance(uv + vec2(0.0, e))), e * 90.0));

    // Walk towards the lamp: the raised frames around the zones hide it.
    vec2 way = lamp.xy - p;
    float reach = length(way), shade = 1.0;
    if (d > 0.045) {
        float s = 0.012;
        for (int i = 0; i < 14; i++) {
            if (s >= reach) break;
            vec2 q = p + way / reach * s;
            float gap = abs(contourDistance(vec2(q.x / aspect, q.y)) - 0.02) - 0.02;
            float above = lamp.z * s / reach - 0.05 * mando1;      // how high the ray is over the frame there
            if (above < 0.0) shade = min(shade, smoothstep(-0.004, 0.012, gap));
            s += max(gap, 0.014);
        }
    }
    vec3 light = normalize(vec3(way, lamp.z));
    float falloff = 1.0 / (1.0 + 5.0 * dot(way, way));
    float lit = max(dot(normal, light), 0.0) * falloff * mix(0.12, 1.0, shade);
    float shine = pow(max(dot(reflect(-light, normal), vec3(0.0, 0.0, 1.0)), 0.0), 24.0) * falloff * shade;

    vec3 warm = mix(vec3(0.62, 0.78, 1.0), vec3(1.0, 0.72, 0.42), mando4);
    warm = mix(warm, 0.5 + 0.5 * cos(6.28318 * (hue + vec3(0.0, 0.33, 0.67))), step(0.001, hue) * 0.5);
    vec3 color = warm * (lit * 1.9 + shine * 0.7) + vec3(0.012, 0.015, 0.03);

    // The openings: walls that go down into the dark, with a glow at the bottom that follows the bass.
    if (d < 0.0) {
        vec2 n = contourNormal(uv);
        float depth = 0.03 + 0.12 * mando1;
        float side = smoothstep(-depth, 0.0, d);
        float facing = max(dot(-n, normalize(way)), 0.0);
        color = warm * side * side * facing * falloff * 1.6;
        color += warm.zyx * (0.05 + 0.5 * iBand1) * smoothstep(0.0, -depth * 1.5, d);
    }
    fragColor = vec4(color * (0.35 + level), 1.0);
}
