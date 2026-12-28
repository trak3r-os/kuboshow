// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Comic
// Mando: 1 = Ink weight
// Mando: 2 = Colour steps
// Mando: 3 = Dot size
// Mando: 4 = Paper background
// You as a comic book hero: fat ink outlines, a few loud flat colours and printing dots in the shadows.
// With a cut-out, a white sticker rim lifts the figure off the black wall.
//! iChannel0 = camera

vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
vec3 toHsv(vec3 c) {
    vec4 p = c.g < c.b ? vec4(c.bg, -1.0, 2.0 / 3.0) : vec4(c.gb, 0.0, -1.0 / 3.0);
    vec4 q = c.r < p.x ? vec4(p.xyw, c.r) : vec4(c.r, p.yzx);
    float d = q.x - min(q.w, q.y);
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-5)), d / (q.x + 1e-5), q.x);
}
vec3 fromHsv(vec3 c) {
    vec3 p = abs(fract(c.x + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

// The printed paper behind the figure: a burst of rays with dots that grow outwards.
vec3 burst(vec2 fragCoord, float dotD) {
    vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    float ang = atan(p.y, p.x + 1e-5);
    float ray = step(0.5, fract(ang * 14.0 / 6.2831853 + iTime * 0.08));
    vec3 c = mix(vec3(1.0, 0.80, 0.10), vec3(0.95, 0.42, 0.08), ray);
    c *= 1.0 - 0.45 * smoothstep(0.12, -0.12, dotD - 0.45 * clamp(length(p) - 0.15, 0.0, 1.0));
    return c * (0.85 + 0.25 * iBand1);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float px = iResolution.y / 600.0;
    float r = (1.3 + 2.8 * mando1 + 0.6 * iOnset1) * px;
    vec2 e = r / iResolution.xy;

    // The middle and four corners: brightness differences make the ink, their mean a calm colour.
    vec4 mid = see(uv);
    vec4 c1 = see(uv + e), c2 = see(uv - e);
    vec4 c3 = see(uv + vec2(e.x, -e.y)), c4 = see(uv + vec2(-e.x, e.y));
    bool cut = iCamera.y > 0.5;
    float paper = smoothstep(0.55, 0.85, mando4);
    vec2 far = (r + 6.0 * px) / iResolution.xy;                 // how far the sticker rim reaches
    // The printing screen, turned 45 degrees.
    float cell = (6.0 + 12.0 * mando3) * px;
    float d = length(fract(mat2(0.7071, -0.7071, 0.7071, 0.7071) * fragCoord / cell) - 0.5);
    if (cut && max(mid.a, max(max(c1.a, c2.a), max(c3.a, c4.a))) < 0.02) {
        // No figure here: the wall (or the paper) and, perhaps, the white rim of a figure close by.
        float near = max(max(see(uv + vec2(far.x, 0.0)).a, see(uv - vec2(far.x, 0.0)).a),
                         max(see(uv + vec2(0.0, far.y)).a, see(uv - vec2(0.0, far.y)).a));
        vec3 behind = paper > 0.0 ? burst(fragCoord, d) * paper : vec3(0.0);
        vec3 rim = mix(behind, turnHue(vec3(1.0, 0.99, 0.94)), smoothstep(0.3, 0.7, near));
        fragColor = vec4(clamp(rim * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
        return;
    }
    float g1 = lum(c1.rgb) * c1.a - lum(c2.rgb) * c2.a, g2 = lum(c3.rgb) * c3.a - lum(c4.rgb) * c4.a;
    float inner = smoothstep(0.11, 0.22, length(vec2(g1, g2)));           // lines inside the figure
    float outer = smoothstep(0.45, 0.9, length(vec2(c1.a - c2.a, c3.a - c4.a)));
    float weight = 2.0 * mid.a + c1.a + c2.a + c3.a + c4.a + 1e-4;
    vec3 soft = (2.0 * mid.rgb * mid.a + c1.rgb * c1.a + c2.rgb * c2.a + c3.rgb * c3.a + c4.rgb * c4.a) / weight;

    // Flat colour: a few hues, strong or none, and a few steps of light.
    vec3 h = toHsv(soft);
    float steps = 2.0 + floor(mando2 * 4.0);                // 2..5 above black
    float v = clamp((h.z - 0.08) * 1.50, 0.0, 1.0);
    v = floor(v * steps + 0.55) / steps;
    float s = h.y < 0.16 ? 0.0 : h.y < 0.50 ? 0.66 : 0.95;
    v = s == 0.0 ? 0.12 + 0.88 * v : 0.32 + 0.68 * v;
    float hh = floor(h.x * 14.0 + 0.5) / 14.0;
    if (s == 0.0) hh = 0.13;
    vec3 col = fromHsv(vec3(hh, max(s, 0.04), v));

    // Skin is painted light and clean, in its own tone: no dots and no ink on it.
    // (Skin always has red above green above blue, so its hue, strength and light are cheap to get.)
    float top_ = mid.r, spread = top_ - mid.b;
    float mh = (mid.g - mid.b) / max(6.0 * spread, 1e-4), ms = spread / max(top_, 1e-4);
    float skin = step(mid.g, mid.r) * step(mid.b, mid.g)
               * smoothstep(0.005, 0.015, mh) * (1.0 - smoothstep(0.100, 0.110, mh))
               * smoothstep(0.24, 0.31, ms) * (1.0 - smoothstep(0.66, 0.72, ms)) * smoothstep(0.28, 0.38, top_);
    // Between a red and a pale stripe the colour looks like skin too: a strong red next door gives it away.
    float red = max(max(c1.r - c1.g, c2.r - c2.g), max(c3.r - c3.g, c4.r - c4.g));
    skin *= 1.0 - smoothstep(0.50, 0.58, red);
    float tan_ = clamp(mh, 0.050, 0.085) * 6.0, rich = clamp(ms * 0.9, 0.34, 0.55);
    vec3 flesh = (top_ > 0.56 ? 1.0 : top_ > 0.40 ? 0.86 : 0.68) * vec3(1.0, 1.0 - rich + rich * tan_, 1.0 - rich);
    col = mix(col, flesh, skin);
    float ink = max(inner * (1.0 - skin), outer);

    // Printing dots: the darker, the fatter.
    float dark = smoothstep(0.50, 0.08, lum(soft));
    float plain = (1.0 - skin) * (1.0 - smoothstep(0.40, 0.50, lum(mid.rgb)));      // no dots on small lights
    float dots = smoothstep(0.09, -0.09, d - 0.50 * sqrt(dark)) * step(0.05, dark) * plain;
    col *= 1.0 - 0.60 * dots;
    float lit = smoothstep(0.62, 0.86, lum(soft));          // pale dots where the light hits
    col = mix(col, vec3(1.0, 0.98, 0.90), lit * smoothstep(0.08, -0.08, d - 0.22) * 0.55 * (1.0 - skin));

    vec3 bg = cut && paper > 0.0 ? burst(fragCoord, d) * paper : vec3(0.0);
    vec3 ink_ = vec3(0.015, 0.01, 0.02);
    col = mix(col, ink_, ink * step(0.02, mando1 + 0.2));
    vec3 color = turnHue(col);

    if (cut) {
        float inside = smoothstep(0.35, 0.65, mid.a);
        color = mix(bg, color, inside);
        // White rim: outside the figure, but close to it. An ink line stays between the two.
        if (inside < 0.99) {
            float near = max(max(see(uv + vec2(far.x, 0.0)).a, see(uv - vec2(far.x, 0.0)).a),
                             max(see(uv + vec2(0.0, far.y)).a, see(uv - vec2(0.0, far.y)).a));
            float ring = smoothstep(0.3, 0.7, near) * (1.0 - inside);
            float close_ = smoothstep(0.02, 0.2, max(max(c1.a, c2.a), max(c3.a, c4.a)));
            color = mix(color, mix(vec3(1.0, 0.99, 0.94), ink_, close_), ring);
        }
        color = mix(color, ink_, ink * inside);
    }
    fragColor = vec4(clamp(color * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
