// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Topography
// Mando: 1 = Line spacing
// Mando: 2 = Flow
// Mando: 3 = Relief
// Mando: 4 = Glow
// Living contour lines flow out of the zones like a topographic map: every fifth line is a bright ridge, the
// terraces fade to black, and a light sweep crosses the wall so the terraces read as stacked paper.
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

// Teal, violet and coral, cycling smoothly.
vec3 palette(float v) {
    float a = fract(v);
    vec3 c = mix(vec3(0.05, 0.85, 0.75), vec3(0.55, 0.30, 0.95), smoothstep(0.0, 0.35, a));
    c = mix(c, vec3(1.0, 0.45, 0.35), smoothstep(0.35, 0.70, a));
    return mix(c, vec3(0.05, 0.85, 0.75), smoothstep(0.70, 1.0, a));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);
    vec3 edge = contourEdge(uv);
    vec2 n = contourNormal(uv);
    float px = 1.0 / iResolution.y;

    float spacing = mix(0.085, 0.022, mando1);
    float t = iTime * (0.05 + 0.20 * mando2);

    // Two octaves of slow noise bend the isolines; the bend grows with the distance from the zones.
    float amp = (0.008 + 0.040 * mando3) * smoothstep(0.0, 0.30, d);
    float bend = amp * (noise(p * 5.0 + vec2(t * 2.0, -t * 1.5)) - 0.5
                      + 0.5 * (noise(p * 11.0 - vec2(t * 3.5, t * 2.5)) - 0.5));
    float phase = (d + bend) / spacing - t * 4.0;   // the isolines flow outwards
    float g = fract(phase);
    float dl = min(g, 1.0 - g) * spacing;           // distance to the nearest line, in picture heights

    // Every fifth line is a thicker, brighter ridge.
    float fifth = 1.0 - step(0.5, mod(floor(phase), 5.0));
    float w = (2.0 + 2.2 * fifth) * px;
    float line = smoothstep(w, w * 0.5, dl);
    float terrace = max(1.0 - dl / (0.5 * spacing), 0.0);   // soft gradient, black at mid-terrace
    terrace *= terrace;

    // A light sweep crosses the wall; each ridge lights its upwind rim and shadows the terrace below it.
    vec2 sdir = normalize(vec2(1.0, 0.36));
    float sc = dot(p, sdir);
    float span = dot(vec2(aspect, 1.0), sdir) + 0.8;
    float spos = mod(iTime * 0.05, 1.0) * span - 0.4;
    float sweep = smoothstep(0.30, 0.0, abs(sc - spos));
    float dph = dot(n, sdir) * (0.004 + 0.012 * mando3) / spacing;
    float g2 = fract(phase - dph);
    float line2 = smoothstep(w, w * 0.5, min(g2, 1.0 - g2) * spacing);
    float lit = max(line - line2, 0.0);
    float shade = max(line2 - line, 0.0);

    vec3 col = palette(phase * 0.2 + edge.y * 1.3);
    float gain = 1.0 + 0.9 * iBand1 + 0.5 * iBand2;
    vec3 color = col * line * (0.30 + 0.70 * fifth) * (0.45 + 1.55 * mando4) * gain;
    color += col * terrace * (0.05 + 0.10 * mando4);
    color += col * terrace * sweep * 0.10;
    color += col * lit * sweep * (0.7 + 0.9 * mando4) * gain;
    color *= 1.0 - 0.8 * shade * sweep;
    color += col * line * fifth * iOnset1 * 1.5;    // the hit lights the ridges
    color *= smoothstep(-0.003, 0.001, d);          // the zones stay black
    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
