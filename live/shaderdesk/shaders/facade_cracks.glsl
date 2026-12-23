// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Cracks
// Mando: 1 = Spread
// Mando: 2 = Crack width
// Mando: 3 = Fallen pieces
// Mando: 4 = Heat
// The wall breaks around the zones: jagged cracks branch out from every contour as a voronoi network and shine with
// molten light, then heal behind a bright travelling front, while single cells drop out and flash pure light.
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

vec2 hash2(vec2 p) {
    p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
    return fract(sin(p) * 43758.5453);
}

// Two-pass 3x3 voronoi (Inigo Quilez): distance to the cell borders, closest cell id in cellId.
float voronoiEdge(vec2 x, out float cellId) {
    vec2 n = floor(x);
    vec2 f = fract(x);
    vec2 mr = vec2(0.0), mg = vec2(0.0);
    float md = 8.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 g = vec2(float(i), float(j));
            vec2 r = g + hash2(n + g) - f;
            float dd = dot(r, r);
            if (dd < md) { md = dd; mr = r; mg = g; }
        }
    }
    cellId = hash(n + mg);
    md = 8.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 g = mg + vec2(float(i), float(j));
            vec2 r = g + hash2(n + g) - f;
            if (dot(mr - r, mr - r) > 0.0001) {
                md = min(md, dot(0.5 * (mr + r), normalize(r - mr)));
            }
        }
    }
    return md;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);
    vec3 edge = contourEdge(uv);

    // Every zone cracks open on its own slow cycle: the region grows, then heals again.
    float cyc = fract(iTime * 0.07 + edge.y * 5.0);
    float grow = sin(cyc * 3.14159);
    float radius = grow * (0.06 + 0.30 * mando1);
    float region = smoothstep(radius, radius - 0.03, d);
    if (d > radius + 0.015 || d < -0.03) {                  // whole wall here, or deep in a zone: nothing to draw
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Jagged crack network: noise pushes the voronoi sample point around.
    float cs = 0.085;
    vec2 vp = p / cs + 0.5 * vec2(noise(p * 17.0), noise(p * 17.0 + 31.7));
    float cellId = 0.0;
    float vb = voronoiEdge(vp, cellId) * cs;

    // Cracks are wide near the zone and thin at the rim of the cracked region.
    float nr = clamp(d / max(radius, 0.001), 0.0, 1.0);
    float halfw = max((0.0015 + 0.0060 * mando2) * mix(1.0, 0.12, nr), 0.0010);
    float core = smoothstep(halfw, 0.0, vb);
    float glow = exp(-vb * 60.0) * 0.6 + exp(-vb * 16.0) * 0.20;

    // Some cells drop out and show pure light for a moment.
    float ph = fract(iTime * 0.35 + cellId * 7.31);
    float flash = smoothstep(0.0, 0.05, ph) * smoothstep(0.14, 0.07, ph);
    float fallen = step(cellId, 0.05 + 0.35 * mando3) * flash * region;

    // Bright front travelling with the rim of the region, outwards and back.
    float front = smoothstep(0.014, 0.0, abs(d - radius)) * step(0.002, radius);

    // Molten light: deep orange around the cracks, white-hot in their core. iBand1 flares it.
    float flare = 1.0 + 2.2 * iBand1 + 1.5 * iOnset1;
    vec3 ember = mix(vec3(1.0, 0.18, 0.02), vec3(1.0, 0.62, 0.18), mando4);
    vec3 white = mix(vec3(1.0, 0.72, 0.42), vec3(1.0, 0.98, 0.90), mando4);

    vec3 color = ember * glow * region * flare;
    color += white * core * region * flare * (0.7 + 0.7 * mando4);
    color += white * fallen * 1.3 * flare;
    color += mix(ember, white, 0.6) * front * (1.0 + 1.5 * iBand1);

    color *= step(0.0, d);
    color += ember * 0.10 * smoothstep(-0.03, 0.0, d) * step(d, 0.0);
    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
