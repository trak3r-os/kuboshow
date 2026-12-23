// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Bricks
// Mando: 1 = Brick size
// Mando: 2 = Wave width
// Mando: 3 = Push
// Mando: 4 = Light behind
// The wall is made of bricks with bright light behind them. A wave that starts at the zones and spreads outwards
// pushes the bricks out one after another: each moving brick scales, tilts and shifts, shows a lit side face and
// lets coloured light out through the gap around it, then settles back.
//! iChannel0 = contours

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);

    // Brick grid: about 14 rows, offset every other row.
    float rows = 14.0;
    float brickH = 1.0 / rows;
    float brickW = brickH * mix(1.8, 3.2, mando1);

    float row = floor(p.y / brickH);
    float offset = mod(row, 2.0) * 0.5 * brickW;
    vec2 bp = vec2(p.x + offset, p.y);
    vec2 brickID = floor(bp / vec2(brickW, brickH));
    vec2 local = fract(bp / vec2(brickW, brickH)) - 0.5;

    // Brick centre in uv space: the contour is evaluated here so a brick moves as one.
    vec2 center = (brickID + 0.5) * vec2(brickW, brickH) - vec2(offset, 0.0);
    vec2 centerUV = vec2(center.x / aspect, center.y);

    float dCenter = contourDistance(centerUV);

    // Bricks whose centre is inside a zone are not drawn.
    if (dCenter < 0.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Zone interiors stay black even where a brick overlaps them.
    if (contourDistance(uv) < 0.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    vec3 eCenter = contourEdge(centerUV);

    // Wave that starts at the zones and spreads outwards, pushing bricks one after another.
    float t = iTime;
    float K = mix(28.0, 6.0, mando2);
    float phase = dCenter * K - t * 2.5 + eCenter.y * 6.28318;
    float push = pow(max(sin(phase), 0.0), 3.0) * mando3 * (0.7 + 0.6 * iBand1);

    // iOnset1 launches a strong push wave.
    push += iOnset1 * mando3 * pow(max(sin(dCenter * K * 0.6 - t * 4.0 + eCenter.y * 6.28318), 0.0), 2.0);
    push = min(push, 1.5);

    // Per-brick direction for shift and tilt.
    float angle = eCenter.y * 6.28318 + brickID.x * 0.7 + brickID.y * 1.3;
    vec2 shiftDir = vec2(cos(angle), sin(angle));
    float scale = 1.0 + push * 0.12;
    vec2 shift = shiftDir * push * 0.10;
    float tilt = push * 0.22 * sin(angle * 1.7 + t * 0.4);

    // Inverse-transform the pixel into the brick's local space.
    vec2 q = local - shift;
    q /= scale;
    float ct = cos(-tilt), st = sin(-tilt);
    q = vec2(q.x * ct - q.y * st, q.x * st + q.y * ct);

    // Brick face and the gap around it.
    float gap = 0.07;
    vec2 edge = abs(q) - (0.5 - gap);
    float edgeDist = max(edge.x, edge.y);
    float inside = smoothstep(0.015, -0.015, edgeDist);

    // Light behind the wall, tinted per zone.
    vec3 lightColor = mix(vec3(1.0, 0.55, 0.15), vec3(0.25, 0.55, 1.0), eCenter.y);
    float lightBehind = mando4 * (1.5 + 1.5 * iBand1);

    // Coloured light escaping through the gap; wider gap and stronger push mean more light.
    float gapMask = smoothstep(-0.02, 0.02, edgeDist);
    float gapGlow = gapMask * (0.12 + push * 3.2 + min(max(edgeDist, 0.0), 0.12) * 4.0) * lightBehind;

    // Brick face: almost black at rest, with a faint rim.
    vec3 brickCol = vec3(0.022, 0.022, 0.030) + lightColor * push * 0.22;
    float rim = smoothstep(-0.05, 0.0, edgeDist) * inside;
    brickCol += vec3(0.09, 0.10, 0.14) * rim * (1.0 - push * 0.7);

    // Lit side face: the edge opposite to the shift catches the light from the gap.
    vec2 axisNormal = abs(q.x) > abs(q.y) ? vec2(sign(q.x), 0.0) : vec2(0.0, sign(q.y));
    float sideFace = max(dot(axisNormal, -shiftDir), 0.0);
    sideFace *= smoothstep(-0.12, -0.03, edgeDist) * inside * push;
    brickCol += lightColor * sideFace * 2.4;

    // Combine brick face and gap glow.
    vec3 color = mix(lightColor * gapGlow, brickCol, inside);

    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
