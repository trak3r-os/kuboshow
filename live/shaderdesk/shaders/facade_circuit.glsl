// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Circuit
// Mando: 1 = Grid size
// Mando: 2 = Pulse speed
// Mando: 3 = Pads
// Mando: 4 = Trace glow
// The wall turns into a circuit board: multi-lane traces with 45 and 90 degree bends cover it, pulses of light run
// along the traces and gather at the zones, whose outlines carry a double trace with fast pulses.
//! iChannel0 = contours

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

// Distance from f to the segment a-b, in cell units.
float segD(vec2 f, vec2 a, vec2 b) {
    vec2 pa = f - a, ba = b - a;
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    return length(pa - ba * h);
}

// Truchet tile with two lanes per edge (at 1/3 and 2/3): straights, 45 degree diagonals or 90 degree bends.
// Every lane endpoint is used exactly once, so traces always connect across cell borders.
// Returns the distance to the nearest trace of this cell, in cell units.
float tileTraces(vec2 f, float h) {
    float d = 8.0;
    if (h < 0.40) {
        d = min(d, segD(f, vec2(0.0, 0.333), vec2(1.0, 0.333)));
        d = min(d, segD(f, vec2(0.0, 0.667), vec2(1.0, 0.667)));
        d = min(d, segD(f, vec2(0.333, 0.0), vec2(0.333, 1.0)));
        d = min(d, segD(f, vec2(0.667, 0.0), vec2(0.667, 1.0)));
    } else if (h < 0.75) {
        d = min(d, segD(f, vec2(0.0, 0.333), vec2(0.333, 0.0)));
        d = min(d, segD(f, vec2(0.0, 0.667), vec2(0.333, 1.0)));
        d = min(d, segD(f, vec2(1.0, 0.333), vec2(0.667, 0.0)));
        d = min(d, segD(f, vec2(1.0, 0.667), vec2(0.667, 1.0)));
    } else {
        d = min(d, segD(f, vec2(0.0, 0.333), vec2(0.333, 0.333)));
        d = min(d, segD(f, vec2(0.333, 0.333), vec2(0.333, 0.0)));
        d = min(d, segD(f, vec2(0.0, 0.667), vec2(0.333, 0.667)));
        d = min(d, segD(f, vec2(0.333, 0.667), vec2(0.333, 1.0)));
        d = min(d, segD(f, vec2(1.0, 0.333), vec2(0.667, 0.333)));
        d = min(d, segD(f, vec2(0.667, 0.333), vec2(0.667, 1.0)));
        d = min(d, segD(f, vec2(1.0, 0.667), vec2(0.667, 0.667)));
        d = min(d, segD(f, vec2(0.667, 0.667), vec2(0.667, 0.0)));
    }
    return d;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);
    vec3 edge = contourEdge(uv);

    float cell = mix(0.055, 0.150, mando1);
    vec2 gp = p / cell;
    vec2 id = floor(gp);
    vec2 f = fract(gp);
    float td = tileTraces(f, hash(id)) * cell;   // distance to the nearest trace, in picture heights

    float core = smoothstep(0.0045, 0.0018, td);
    float glow = exp(-td * mix(120.0, 45.0, mando4)) * (0.15 + 0.85 * mando4);

    // Round solder pads on some cells.
    float pad = step(hash(id + 7.7), 0.10 + 0.50 * mando3) * smoothstep(0.14, 0.10, length(f - 0.5));

    // Equalizer: every vertical band of the wall follows one audio band.
    float bi = floor(uv.x * 8.0);
    float lv = mix(iBand1, iBand2, step(0.5, bi));
    lv = mix(lv, iBand3, step(1.5, bi));
    lv = mix(lv, iBand4, step(2.5, bi));
    lv = mix(lv, iBand5, step(3.5, bi));
    lv = mix(lv, iBand6, step(4.5, bi));
    lv = mix(lv, iBand7, step(5.5, bi));
    lv = mix(lv, iBand8, step(6.5, bi));
    float eq = 0.30 + 1.70 * lv;

    // Trace colour: green, cyan or amber per cell.
    float ch = hash(id + 3.1);
    vec3 tcol = ch < 0.40 ? vec3(0.25, 1.00, 0.45) : (ch < 0.75 ? vec3(0.25, 0.90, 1.00) : vec3(1.00, 0.62, 0.18));
    vec3 pcol = mix(tcol, vec3(1.0), 0.55);

    float nr = smoothstep(0.30, 0.0, d);   // traces near the zones are brighter

    vec3 color = tcol * (core * 0.45 + glow * 0.30) * (0.5 + 1.5 * nr) * eq;
    color += tcol * pad * (0.35 + nr + 0.5 * iBand1) * eq;

    // Pulses of light running along the lanes of this row and column.
    float t = iTime * (0.05 + 0.45 * mando2);
    float row = floor(p.y / cell);
    float col = floor(p.x / cell);
    float orb = 0.0;
    for (int j = 0; j < 2; j++) {
        float fj = float(j);
        float ly = (row + 0.333 + 0.334 * fj) * cell;
        float ph = fract(t * (0.5 + hash(vec2(row, fj + 1.0))) + hash(vec2(row, fj + 5.0)));
        float u = hash(vec2(row, fj + 9.0)) < 0.5 ? ph : 1.0 - ph;
        orb += exp(-length((p - vec2((u * 1.4 - 0.2) * aspect, ly)) / cell) * 12.0);
        float lx = (col + 0.333 + 0.334 * fj) * cell;
        float pv = fract(t * (0.5 + hash(vec2(col, fj + 21.0))) + hash(vec2(col, fj + 25.0)));
        float v = hash(vec2(col, fj + 29.0)) < 0.5 ? pv : 1.0 - pv;
        orb += exp(-length((p - vec2(lx, v * 1.4 - 0.2)) / cell) * 12.0);
    }
    color += pcol * orb * 0.55 * (0.6 + 1.2 * nr) * eq * (1.0 + 0.8 * iOnset1);
    color += tcol * orb * (core + glow) * 2.2 * eq;

    // Pulses gather at the zones: a ring of light shrinks onto each contour, lighting the traces it crosses.
    float g = fract(iTime * 0.20 + edge.y * 3.0);
    float ring = smoothstep(0.030, 0.0, abs(d - (1.0 - g) * 0.30)) * smoothstep(0.0, 0.15, g) * (1.0 - g);
    color += pcol * ring * (core + glow) * 1.8 * eq;

    // Double trace around every zone, with fast pulses running along it (x * z = length along the contour).
    float along = edge.x * edge.z;
    float ft = iTime * (1.0 + 2.0 * mando2);
    float pa = pow(fract(along * 6.0 - ft + edge.y * 7.0), 8.0);
    float pb = pow(fract(along * 6.0 - ft + edge.y * 7.0 + 0.5), 8.0);
    float line1 = smoothstep(0.008, 0.002, abs(d - 0.012));
    float line2 = smoothstep(0.008, 0.002, abs(d - 0.026));
    color += pcol * (line1 * (0.20 + 2.2 * pa) + line2 * (0.20 + 2.2 * pb)) * (0.6 + 0.8 * iBand1);

    color *= step(0.0, d);
    color += tcol * 0.05 * smoothstep(-0.02, 0.0, d) * step(d, 0.0);
    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
