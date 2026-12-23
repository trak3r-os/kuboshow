// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Echo
// Mando: 1 = Spacing
// Mando: 2 = Speed
// Mando: 3 = Dashes
// Mando: 4 = Seam light
// Every zone sends copies of its own outline out over the wall like a neon tunnel: bands are born at the
// contour and travel outwards, widening, spreading and shifting colour, dashed in alternation, while bright
// sparks run along the seams where the echoes of two zones meet.
//! iChannel0 = contours

vec3 neon(float h) {
    h = mod(h, 3.0);
    vec3 mag = vec3(1.0, 0.08, 0.55);
    vec3 cya = vec3(0.05, 0.85, 1.0);
    vec3 amb = vec3(1.0, 0.50, 0.08);
    if (h < 1.0) return mix(mag, cya, h);
    if (h < 2.0) return mix(cya, amb, h - 1.0);
    return mix(amb, mag, h - 2.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);
    vec3 edge = contourEdge(uv);
    float zone = edge.y;
    float arc = edge.x * edge.z;
    float outside = step(0.0, d);

    // Each zone keeps its own colour family (magenta, cyan or amber) and its own phase.
    float fam = floor(zone * 3.0);
    float travel = iTime * (0.15 + 0.55 * mando2) + zone * 7.0;

    // Bands are born at the contour and travel outwards; the sqrt warp widens and spaces them with distance.
    float w = sqrt(max(d, 0.0) * 1.8 + 0.03);
    float spacing = mix(0.10, 0.26, mando1);
    float bw = w / spacing - travel;
    float band = floor(bw);
    float bd = abs(fract(bw) - 0.5) * spacing;
    float core = smoothstep(0.030, 0.010, bd);
    float halo = exp(-bd * 15.0) * 0.28;

    // Dashed and solid bands in alternation; the dashes chase around the zone.
    float chase = fract(arc * mix(18.0, 55.0, mando3) - iTime * (0.5 + 1.0 * mando2));
    float dash = mix(smoothstep(0.30, 0.45, chase), 1.0, mod(band, 2.0));

    float amp = (1.0 + 0.7 * iBand1 + 0.6 * iOnset1) * outside
              * smoothstep(0.0, 0.02, d) * (0.30 + 0.70 * exp(-d * 1.1));
    vec3 col = neon(fam + d * 1.5 - travel * 0.2);
    vec3 color = col * (core + halo) * dash * amp * 1.2;

    // The zone's own outline, the source of the echoes.
    color += neon(fam) * smoothstep(0.005, 0.002, abs(d))
           * mix(0.15, 1.0, outside) * (1.0 + 0.5 * iBand1) * 1.3;

    // Seams: the nearest zone changes between nearby samples; sparks run along the halfway line.
    float e = 3.0 / iResolution.y;
    vec3 eR = contourEdge(uv + vec2(e / aspect, 0.0));
    vec3 eL = contourEdge(uv - vec2(e / aspect, 0.0));
    vec3 eU = contourEdge(uv + vec2(0.0, e));
    vec3 eD = contourEdge(uv - vec2(0.0, e));
    float sx = step(0.02, abs(eR.y - zone)) + step(0.02, abs(eL.y - zone));
    float sy = step(0.02, abs(eU.y - zone)) + step(0.02, abs(eD.y - zone));
    float seam = min(sx + sy, 1.0) * outside;
    float nz = zone;
    if (abs(eR.y - zone) > 0.02) nz = eR.y;
    else if (abs(eL.y - zone) > 0.02) nz = eL.y;
    else if (abs(eU.y - zone) > 0.02) nz = eU.y;
    else if (abs(eD.y - zone) > 0.02) nz = eD.y;
    float sc = p.x * sy + p.y * sx;   // coordinate along the seam
    float sp = fract(sc * 7.0 - iTime * 1.6);
    float spark = smoothstep(0.0, 0.12, sp) * smoothstep(0.30, 0.12, sp);
    vec3 seamCol = mix(neon(fam), neon(floor(nz * 3.0)), 0.5);
    color += mix(seamCol, vec3(1.0), 0.45) * seam * (0.18 + spark * 1.5) * mando4 * (0.7 + 0.6 * iBand2);

    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
