// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Blueprint
// Mando: 1 = Sweep speed
// Mando: 2 = Offsets
// Mando: 3 = Grid
// Mando: 4 = Ticks
// A warm laser plane sweeps the wall and leaves an architect's drawing behind it: double contour lines with
// corner crosses, long dashed construction guides, offset outlines with ruler ticks and a fine grid by the laser.
//! iChannel0 = contours

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);
    if (d < -0.015) {                                       // the zones stay black
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec3 edge = contourEdge(uv);
    float outside = step(0.0, d);

    // The laser plane: four phases, each crossing the wall in another direction.
    float t = iTime * (0.06 + 0.20 * mando1);
    float u = fract(t);
    float ph = mod(floor(t), 4.0);
    vec2 lp, sd;
    if (ph < 1.0)      { lp = vec2(mix(-0.06, aspect + 0.06, u), 0.5); sd = vec2(1.0, 0.0); }
    else if (ph < 2.0) { lp = vec2(0.5 * aspect, mix(-0.06, 1.06, u)); sd = vec2(0.0, 1.0); }
    else if (ph < 3.0) { lp = vec2(mix(aspect + 0.06, -0.06, u), 0.5); sd = vec2(-1.0, 0.0); }
    else               { lp = vec2(0.5 * aspect, mix(1.06, -0.06, u)); sd = vec2(0.0, -1.0); }
    float ahead = dot(p - lp, sd);
    float ld = abs(ahead);
    // The drawing lights up behind the laser, dims with distance behind it and fades before the cycle ends.
    float reveal = smoothstep(-0.02, 0.05, -ahead) * (1.0 - 0.55 * smoothstep(0.2, 1.2, -ahead));
    reveal *= 1.0 - smoothstep(0.78, 1.0, u);
    reveal = max(reveal, 0.20);                      // the drawing never leaves the wall completely

    vec3 warm = vec3(1.0, 0.52, 0.18);
    vec3 cyan = vec3(0.30, 0.80, 1.0);
    vec3 ink = mix(vec3(0.90, 0.96, 1.0), vec3(0.35, 0.90, 1.0), edge.y);

    // The laser itself, warm, with bass and onsets making it hit harder.
    vec3 color = warm * (smoothstep(0.004, 0.0015, ld) * 1.7 + exp(-ld * 22.0) * 0.30)
               * (1.0 + 0.6 * iBand1 + 0.7 * iOnset1) * outside;

    // Fine square grid, glowing only near the laser.
    vec2 gf = abs(fract(p * 20.0) - 0.5);
    color += cyan * smoothstep(0.5, 0.46, max(gf.x, gf.y)) * exp(-ld * 9.0)
           * (0.03 + 0.30 * mando3) * (1.0 + 0.4 * iBand2) * outside;

    // Double contour line: a crisp outer stroke and a faint inner one.
    float outline = smoothstep(0.0045, 0.0015, abs(d - 0.006));
    float inner = smoothstep(0.0035, 0.0012, abs(d + 0.005)) * 0.35;

    // Corner crosses: the Laplacian of the distance field peaks around convex corners. They stay near the contour.
    float cross_ = 0.0;
    if (d < 0.035) {
        float e = 3.0 / iResolution.y;
        vec2 ex = vec2(e / aspect, 0.0);
        vec2 ey = vec2(0.0, e);
        float lap = (contourDistance(uv + ex) + contourDistance(uv - ex)
                   + contourDistance(uv + ey) + contourDistance(uv - ey) - 4.0 * d) / (e * e);
        float corner = smoothstep(20.0, 60.0, lap);
        if (corner > 0.0) {
            vec2 rel = contourNormal(uv) * d;   // offset from the nearest contour point, the corner near corners
            cross_ = corner * max(smoothstep(0.005, 0.002, abs(rel.x)) * smoothstep(0.024, 0.014, abs(rel.y)),
                                  smoothstep(0.005, 0.002, abs(rel.y)) * smoothstep(0.024, 0.014, abs(rel.x)));
        }
    }
    color += ink * (outline + inner + cross_ * 1.3) * reveal * step(-0.015, d) * (1.0 + 0.3 * iBand1);

    // Construction guides: scan along x and y for edges that share our own row or column.
    vec2 bestH = uv, bestV = uv;
    float bdH = 1.0, bdV = 1.0, bsH = 1.0, bsV = 1.0;
    for (int i = 1; i <= 3; i++) {
        float s = 0.05 * float(i * (i + 1) / 2);
        if (d > s + 0.004) continue;                        // no contour can be that close
        vec2 ox = vec2(s / aspect, 0.0);
        vec2 oy = vec2(0.0, s);
        vec2 qR = clamp(uv + ox, vec2(0.0), vec2(1.0));
        vec2 qL = clamp(uv - ox, vec2(0.0), vec2(1.0));
        vec2 qU = clamp(uv + oy, vec2(0.0), vec2(1.0));
        vec2 qD = clamp(uv - oy, vec2(0.0), vec2(1.0));
        float dR = abs(contourDistance(qR));
        float dL = abs(contourDistance(qL));
        float dU = abs(contourDistance(qU));
        float dD = abs(contourDistance(qD));
        if (dR < bdH) { bdH = dR; bestH = qR; bsH = s; }
        if (dL < bdH) { bdH = dL; bestH = qL; bsH = s; }
        if (dU < bdV) { bdV = dU; bestV = qU; bsV = s; }
        if (dD < bdV) { bdV = dD; bestV = qD; bsV = s; }
    }
    float guideH = 0.0, guideV = 0.0;
    if (bdH <= 0.0035) guideH = step(0.6, abs(contourNormal(bestH).y)) * (1.0 - 0.6 * smoothstep(0.12, 0.35, bsH));
    if (bdV <= 0.0035) guideV = step(0.6, abs(contourNormal(bestV).x)) * (1.0 - 0.6 * smoothstep(0.12, 0.35, bsV));
    float dashH = smoothstep(0.30, 0.45, fract(p.x * 8.0 - iTime * 0.05));
    float dashV = smoothstep(0.30, 0.45, fract(p.y * 8.0 - iTime * 0.05));
    color += cyan * (guideH * dashH + guideV * dashV) * step(0.008, d) * reveal * 0.55;

    // Offset outlines fading outwards, with ruler ticks along them.
    float nOff = 2.0 + floor(mando2 * 4.0);
    float spacing = 0.030;
    float k = floor(d / spacing + 0.5);
    float offs = 0.0;
    if (k >= 1.0 && k <= nOff) offs = smoothstep(0.0035, 0.0012, abs(d - k * spacing)) * (1.0 - k / (nOff + 1.0));
    float ta = fract(edge.x * edge.z / 0.022);
    float onTick = smoothstep(0.16, 0.06, min(ta, 1.0 - ta));
    float dm = mod(d, spacing);
    float ticks = onTick * smoothstep(0.012, 0.005, dm) * step(0.010, d) * step(d, nOff * spacing + 0.012)
                * (1.0 - 0.7 * smoothstep(0.02, nOff * spacing + 0.02, d)) * mando4;
    color += ink * (offs * 0.45 + ticks * 0.6) * reveal * outside;

    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
