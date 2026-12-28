// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Matrix
// Mando: 1 = Symbol size
// Mando: 2 = Background rain
// Mando: 3 = Rain speed
// Mando: 4 = Ghost picture
// Green symbols rain down the wall and their brightness draws you: your face, your shirt and your arms
// appear in the code, with a bright rim round the silhouette.
//! iChannel0 = camera

vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float hash(vec2 p) {                                        // of the bits: it stays good after hours of show
    uvec2 q = floatBitsToUint(p);
    uint n = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    n = (n ^ (n >> 16)) * 2246822519u;
    n = (n ^ (n >> 13)) * 3266489917u;
    return float(n >> 8) / 16777216.0;
}

// Sixteen symbols of our own, 5 x 5 bits each, top row first.
const int GLYPHS[16] = int[16](5214545, 31535376, 18400332, 14843016, 32544904, 2320450, 5227596, 22709324,
                               29391948, 8665359, 4357589, 32668803, 28643675, 15243268, 17553313, 6585420);

float light(vec4 c, bool cut) {
    float y = lum(c.rgb);
    return cut ? c.a * (0.28 + 0.85 * smoothstep(0.10, 0.80, y)) : 0.75 * pow(smoothstep(0.20, 0.95, y), 2.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = floor(mix(9.0, 21.0, mando1) * iResolution.y / 600.0 + 0.5);
    vec2 cell = floor(fragCoord / px);
    vec2 f = fract(fragCoord / px);
    vec2 one = px / iResolution.xy;
    vec2 uv = (cell + 0.5) * one;
    float rows = iResolution.y / px;
    bool cut = iCamera.y > 0.5 || iCamera.x < 0.01;

    // Two streams fall down every column, each with its own speed and length.
    float speed = 0.25 + 1.5 * mando3;
    float trail = 0.0, head = 0.0;
    for (int i = 0; i < 2; i++) {
        float h = hash(vec2(cell.x, 3.7 + float(i) * 11.3));
        float v = speed * (0.22 + 0.5 * hash(vec2(cell.x, 9.1 + float(i))));
        float span = 0.7 + 0.9 * hash(vec2(cell.x, 21.0 + float(i)));
        float x = fract((cell.y / rows + iTime * v) / span + h);      // 0 at the head, 1 at the end of the tail
        trail = max(trail, pow(max(1.0 - x * 2.0, 0.0), 1.6));
        head = max(head, step(x, 1.0 / (rows * span)));
    }

    vec4 mine = camera(uv);
    float here = light(mine, cut);
    float rim = 0.0;
    if (cut) {
        if (mine.a > 0.5) rim = 1.0 - min(min(camera(min(uv + vec2(one.x, 0.0), vec2(0.998))).a, camera(uv - vec2(one.x, 0.0)).a),
                                          camera(min(uv + vec2(0.0, one.y), vec2(0.998))).a);
    } else {
        // Without a cut-out, the outlines of things draw them.
        float y = lum(mine.rgb);
        float slope = abs(y - lum(camera(min(uv + vec2(one.x, 0.0), vec2(0.998))).rgb)) + abs(y - lum(camera(min(uv + vec2(0.0, one.y), vec2(0.998))).rgb));
        rim = 1.4 * smoothstep(0.08, 0.45, slope);
    }

    // Which symbol: it changes now and then, faster at the head of a stream.
    float k = hash(cell + 17.0);
    float tick = floor(iTime * (0.4 + 2.0 * k * k + 6.0 * head) + k * 31.0);
    int glyph = int(hash(cell + vec2(tick * 7.13, tick * 3.71)) * 15.99);
    vec2 g = (f - 0.5) * 1.24 + 0.5;                    // room between the symbols
    float ink = 0.0;
    if (g.x >= 0.0 && g.x < 1.0 && g.y >= 0.0 && g.y < 1.0) {
        ivec2 q = ivec2(g * 5.0);
        ink = float((GLYPHS[glyph] >> (q.y * 5 + 4 - q.x)) & 1);
    }

    float person = here * (0.80 + 0.45 * trail) + rim * 0.55;
    float wet = trail * mando2 * (0.95 - 0.45 * mando2) * (1.0 + 0.8 * iBand1) * (1.0 - smoothstep(0.02, 0.2, here));
    if (!cut) wet *= 0.7;
    float v = min(person + wet, 1.25) * mix(0.5, 1.0, iCamera.x);

    vec3 color = vec3(0.04, 1.0, 0.25) * v;
    color += vec3(0.55, 0.0, 0.45) * smoothstep(0.62, 1.15, v);           // the brightest turn whitish
    color += vec3(0.6, 0.85, 0.65) * head * (0.45 * mando2 + here * 0.6) * mix(0.5, 1.0, iCamera.x);
    color *= ink;

    // A faint smooth picture under the symbols makes the figure easier to read from far away.
    color += vec3(0.0, 0.55, 0.16) * light(camera(fragCoord / iResolution.xy), cut) * 0.8 * mando4;

    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
