// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Oil
// Mando: 1 = Brush size
// Mando: 2 = Colour richness
// Mando: 3 = Paint relief
// Mando: 4 = Swirl
// A portrait painted live in thick oil: brush strokes that run along your shapes,
// rich colour and ridges of paint that catch the light.
//! pasada A
//! iChannel0 = camera
//! iChannel1 = buffer:A filtro=cercano
// rgb = calm colour (black outside the cut-out), a = direction of the brush, half turns 0..1.
// Only the lower left quarter is worked out: the picture at half size, which is all the brushes need.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    if (any(greaterThan(fragCoord, 0.5 * iResolution.xy + 2.0))) {
        fragColor = vec4(0.0);
        return;
    }
    vec2 uv = 2.0 * fragCoord / iResolution.xy;
    float px = iResolution.y / 600.0;
    vec2 e = 5.0 * px / iResolution.xy;
    vec4 m = camera(clamp(uv, 0.002, 0.998));
    if (m.a < 0.02) {                                           // empty board: nothing to work out
        fragColor = vec4(0.0, 0.0, 0.0, 0.25);
        return;
    }
    vec4 r = camera(clamp(uv + vec2(e.x, -0.3 * e.y), 0.002, 0.998));
    vec4 u = camera(clamp(uv + vec2(-0.3 * e.x, e.y), 0.002, 0.998));
    const vec3 y = vec3(0.299, 0.587, 0.114);
    float lm = dot(m.rgb * m.a, y);
    vec2 g = vec2(dot(r.rgb * r.a, y) - lm, dot(u.rgb * u.a, y) - lm) * 1.6;

    // A calm colour that keeps edges: the neighbours that agree with the middle count more.
    vec3 dr = r.rgb - m.rgb, du = u.rgb - m.rgb;
    float wm = 1.5 * m.a + 1e-4, wr = r.a / (1.0 + 30.0 * dot(dr, dr)), wu = u.a / (1.0 + 30.0 * dot(du, du));
    vec3 colour = (m.rgb * wm + r.rgb * wr + u.rgb * wu) / (wm + wr + wu);
    float rim = 1.0 - min(r.a, u.a);                             // the cloth shines green on the edge
    colour.g = mix(colour.g, min(colour.g, 0.5 * (colour.r + colour.b)), rim);
    colour *= step(0.5, m.a);                                   // no half tones on the edge of the board

    // Strokes run along the edges; where the picture is flat they follow slow swirls.
    vec2 p = vec2(uv.x * iResolution.x / iResolution.y, uv.y);
    float swirl = sin(p.x * 5.0 + iTime * 0.21 + 2.0 * sin(p.y * 6.0 - iTime * 0.13)) * (0.1 + 0.8 * mando4) + 0.18;
    float along = fract((atan(g.y, g.x + 1e-5) + 1.5707963) / 3.14159265);
    float sure = smoothstep(0.03, 0.14, length(g));
    float turn = fract(along - swirl + 0.5) - 0.5;
    float angle = fract(swirl + turn * sure);
    // The brush keeps its direction from frame to frame, so the strokes do not boil.
    if (iFrame > 1) {
        float before = texelFetch(iChannel1, ivec2(fragCoord), 0).a;
        angle = fract(before + (fract(angle - before + 0.5) - 0.5) * 0.35);
    }
    fragColor = vec4(colour, angle);
}
//! pasada Image
//! iChannel0 = buffer:A filtro=cercano
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = iResolution.y / 600.0;
    float size_ = (8.0 + 15.0 * mando1) * px;
    ivec2 limit = textureSize(iChannel0, 0) / 2;          // the painted quarter
    vec4 under = texelFetch(iChannel0, ivec2(0.5 * fragCoord), 0);
    vec2 grid_ = fragCoord / size_ - 0.5;
    vec2 cell = floor(grid_), near_ = step(0.5, grid_ - cell);

    // The three nearest dabs: each takes one colour and one direction, the one painted last lies on top.
    vec3 paint = under.rgb;
    float top = -1.0, ridge = 0.0;
    for (int k = 0; k < 3; k++) {
        vec2 id = cell + (k == 0 ? near_ : k == 1 ? vec2(1.0 - near_.x, near_.y) : vec2(near_.x, 1.0 - near_.y));
        float n = hash(id + 0.37);
        vec2 centre = (id + 0.25 + 0.5 * vec2(n, fract(n * 27.31))) * size_;
        vec2 off = (fragCoord - centre) / size_;
        if (n <= top || dot(off, off) > 1.0) continue;          // it lies below, or does not reach here
        vec4 s = texelFetch(iChannel0, clamp(ivec2(0.5 * centre), ivec2(0), limit), 0);
        // The direction of the dab, without the cost of a sine and a cosine.
        vec2 dir = vec2(1.0 - 2.0 * s.a, 4.0 * s.a * (1.0 - s.a));
        vec2 q = vec2(dot(off, dir) * 1.04, dot(off, vec2(-dir.y, dir.x)) * 1.68);
        float bristle = abs(fract(q.y * 1.75 + n * 6.4 + q.x * q.x * 0.5) - 0.5) * 4.0 - 1.0;
        float reach = dot(q, q) + 0.14 * bristle * abs(q.x);
        if (reach > 1.0 || max(s.r, max(s.g, s.b)) < 0.035) continue;
        top = n;
        float cover = smoothstep(1.0, 0.72, reach);
        paint = mix(paint, s.rgb * (0.90 + 0.22 * fract(n * 91.7)), cover);
        ridge = (0.55 * bristle + 0.9 * q.y - 0.35 * q.x) * cover;
    }
    // A fine brush last, for what is much darker than the dabs around it: eyes, mouth, folds.
    const vec3 lum = vec3(0.299, 0.587, 0.114);
    float fine = smoothstep(0.10, 0.28, dot(paint - under.rgb, lum)) * step(0.035, max(under.r, under.g));
    paint = mix(paint, under.rgb * 0.8, fine);

    // Rich pigments: push the colour away from grey and deepen the darks.
    float grey = dot(paint, vec3(0.299, 0.587, 0.114));
    vec3 color = mix(vec3(grey), paint, 1.15 + 1.1 * mando2 + 0.3 * iBand2);
    color = clamp(color, 0.0, 1.0);
    color = mix(color, color * color * (3.0 - 2.0 * color), 0.55);
    color *= 1.0 + ridge * (0.08 + 0.36 * mando3) * (1.0 + 0.5 * iOnset1);
    if (abs(hue - 0.5) > 0.002) color = turnHue(color);
    fragColor = vec4(clamp(color * (0.33 + level), 0.0, 1.0), 1.0);
}
