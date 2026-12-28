// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Mosaic
// Mando: 1 = Glass size
// Mando: 2 = Lead width
// Mando: 3 = Light through
// Mando: 4 = Background glass
// You as a stained glass window come to life: jewel coloured panes held in lead,
// with a painter's dark lines for the face and a slow beam of light passing through.
//! iChannel0 = camera

vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
vec2 hash2(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(vec2(p.x * p.y, p.x * p.y * 37.71 + p.x));
}
// Glass comes in a few strong colours: deeper, purer, never washed out.
vec3 jewel(vec3 c) {
    float high = max(c.r, max(c.g, c.b)), low = min(c.r, min(c.g, c.b));
    vec3 pure = (c - low * 0.75) / max(high - low * 0.75, 0.05);
    float colourful = smoothstep(0.02, 0.12, high - low);
    float v = 0.14 + 0.90 * smoothstep(0.02, 0.80, high);
    return mix(vec3(0.82, 0.92, 1.0) * v, pure * v, colourful);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float px = iResolution.y / 600.0;
    vec4 here = see(uv);
    bool cut = iCamera.y > 0.5;
    float behind = smoothstep(0.5, 1.0, mando4);
    if (cut && behind <= 0.0 && here.a < 0.02) {                // bare wall
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    float size_ = (15.0 + 26.0 * mando1) * px;
    vec2 p = fragCoord / size_;
    vec2 ip = floor(p - 0.5), fp = p - ip;

    // The nearest two seeds of glass among the four around; the lead runs half way between them.
    float best = 8.0, second = 8.0;
    vec2 near_ = vec2(0.0), next_ = vec2(1.0), id = vec2(0.0);
    for (int k = 0; k < 4; k++) {
        vec2 g = vec2(float(k & 1), float(k >> 1));
        vec2 q = g + 0.18 + 0.64 * hash2(ip + g) - fp;
        float d = dot(q, q);
        if (d < best) { second = best; next_ = near_; best = d; near_ = q; id = ip + g; }
        else if (d < second) { second = d; next_ = q; }
    }
    float edge = 0.5 * (second - best) / max(length(next_ - near_), 1e-3);     // distance to the lead, in cells

    vec2 centre = (p + near_) * size_ / iResolution.xy;
    vec4 pane = see(centre);
    vec2 rnd = hash2(id + 5.3);

    // One colour a pane, taken at its middle; a pane cut by the outline takes the colour found here.
    vec3 base = cut && pane.a < 0.6 ? here.rgb : pane.rgb;
    vec3 glass = jewel(base) * (0.82 + 0.36 * rnd.x);

    // The painter's brush: what is much darker than the pane is painted on it, so that faces stay.
    float fine = smoothstep(0.10, 0.30, lum(base) - lum(here.rgb));
    glass *= 1.0 - 0.82 * fine * here.a;

    float inside = cut ? smoothstep(0.35, 0.65, here.a) : 1.0;
    if (cut && behind > 0.0) {
        vec3 night = mix(vec3(0.03, 0.05, 0.22), vec3(0.16, 0.03, 0.22), rnd.y);
        night *= 0.6 + 0.8 * rnd.x + 0.3 * sin(iTime * 0.7 + rnd.y * 6.28);
        glass = mix(night * behind, glass, inside);
    } else {
        glass *= inside;
    }

    // Light coming through: a slow slanted beam, uneven blown glass, each pane brighter in its middle.
    float along = uv.x * 0.8 + uv.y * 0.6;
    float off = fract(along * 0.55 - iTime * 0.09) - 0.5;
    float beam = max(1.0 - 12.0 * off * off, 0.0);
    beam *= beam;
    // (Triangle waves: they look like sines through glass and cost much less.)
    float bend = abs(fract(fragCoord.y / px * 0.018 + rnd.y * 1.4) - 0.5);
    float ripple = abs(fract(fragCoord.x / px * 0.025 + rnd.x * 3.0 + bend * 1.3) - 0.5) * 4.0 - 1.0;
    float flicker = abs(fract(iTime * (0.1 + 0.16 * rnd.y) + rnd.x * 5.0) - 0.5) * 4.0 - 1.0;
    float light = 0.90 + 0.10 * ripple + mando3 * (0.75 * beam + 0.14 * flicker - 0.18) + 0.25 * iBand1;
    light += 0.22 * smoothstep(0.0, 0.45, edge) + 0.35 * iOnset1 * step(0.7, rnd.y);
    glass *= light;
    glass += vec3(1.0, 0.95, 0.8) * beam * mando3 * 0.16 * smoothstep(0.15, 0.6, lum(glass));

    // The lead: dark came with a dull shine on its upper side.
    float width = (0.8 + 3.2 * mando2) * px / size_;
    float aa = 0.8 * px / size_;
    float lead = 1.0 - smoothstep(width - aa, width + aa, edge);
    float shine = clamp(dot(near_, vec2(1.3, -1.7)), 0.0, 1.0);
    float alive = max(inside, cut ? behind : 0.0);
    vec3 metal = vec3(0.035, 0.035, 0.045) + vec3(0.12, 0.12, 0.14) * shine * smoothstep(0.0, width, edge);
    vec3 color = mix(glass, metal * alive, lead);
    if (cut) {                                          // a came round the figure
        float rim = smoothstep(0.02, 0.25, here.a) * (1.0 - smoothstep(0.55, 0.95, here.a));
        color = mix(color, vec3(0.16, 0.15, 0.17), rim * (1.0 - behind));
    }
    if (abs(hue - 0.5) > 0.002) color = turnHue(color);
    fragColor = vec4(clamp(color * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
