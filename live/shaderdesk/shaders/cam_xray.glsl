// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera X-Ray
// Mando: 1 = Scan speed
// Mando: 2 = Edges
// Mando: 3 = Afterglow
// Mando: 4 = Film grain and ruler
// An X-ray of you: a ghostly blue body with bright rims, the picture turned inside out, and a scanning bar
// that sweeps down and lights everything it passes.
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
vec2 read(vec2 uv, bool cut) {                              // brightness and cut-out
    vec4 c = camera(uv);
    return vec2(lum(c.rgb) * (cut ? c.a : 1.0), c.a);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    bool cut = iCamera.y > 0.5 || iCamera.x < 0.01;

    // The bar comes down, again and again; behind it the plate glows and slowly fades.
    float bar = 1.0 - fract(iTime * (0.08 + 0.34 * mando1)) * 1.2 + 0.1;
    float behind = fract((uv.y - bar) / 1.2);               // 0 at the bar, growing above it
    float fresh = exp(-behind * mix(9.0, 0.6, mando3));
    float lit = mix(0.36 + 0.55 * mando3 * mando3, 1.25, fresh);

    float near = exp(-abs(uv.y - bar) * 60.0);
    vec2 p = uv;
    p.x += near * 0.006 * sin(uv.y * 220.0 + iTime * 20.0);
    vec2 here = read(p, cut);
    vec2 e = max(cameraTexel() * 1.6, vec2(2.0) / iResolution.xy);
    vec2 l = read(p - vec2(e.x, 0.0), cut), r = read(p + vec2(e.x, 0.0), cut);
    vec2 d = read(p - vec2(0.0, e.y), cut), u = read(p + vec2(0.0, e.y), cut);
    float edge = smoothstep(0.05, 0.45, length(vec2(r.x - l.x, u.x - d.x)));

    float density;
    if (cut) {
        // How close the outline is: a ring of readings further out.
        vec2 w = vec2(0.035 / aspect, 0.035);
        float round_ = camera(p + vec2(w.x, 0.0)).a + camera(p - vec2(w.x, 0.0)).a + camera(p + vec2(0.0, w.y)).a
                     + camera(p - vec2(0.0, w.y)).a + camera(p + w * 0.7).a + camera(p - w * 0.7).a;
        float depth = smoothstep(0.35, 1.0, round_ / 6.0);              // 1 deep inside
        float rim = here.y * (1.0 - depth);
        float inverted = 1.0 - smoothstep(0.05, 0.85, here.x / max(here.y, 0.01));
        density = here.y * (0.07 + 0.34 * inverted + 0.16 * depth * depth) + rim * 0.75 + edge * 1.3 * mando2;
    } else {
        float inverted = 1.0 - smoothstep(0.04, 0.80, here.x);
        density = 0.05 + 0.60 * inverted * inverted + edge * 1.7 * mando2;
        density *= step(0.001, iCamera.x);
    }
    density *= lit;

    // Blue film: dark blue, then cyan, then nearly white.
    vec3 color = vec3(0.05, 0.28, 0.85) * min(density * 1.5, 1.0);
    color += vec3(0.15, 0.60, 0.45) * smoothstep(0.30, 0.85, density);
    color += vec3(0.70, 0.25, 0.10) * smoothstep(0.75, 1.2, density);

    // The bar itself.
    float thin = smoothstep(2.5, 0.5, abs(uv.y - bar) * iResolution.y);
    color += vec3(0.35, 0.95, 1.0) * (thin * 0.9 + near * 0.28 * (1.0 + iBand1));

    float grain = hash(floor(fragCoord / 2.0) + floor(iTime * 20.0) * vec2(13.0, 31.0)) - 0.5;
    color *= 1.0 + grain * 0.9 * mando4;

    // A ruler down the left side, as on a medical screen.
    float unit = uv.y * 30.0;
    float tick = step(abs(fract(unit) - 0.5) * iResolution.y / 30.0, 1.5);
    float longer = step(mod(floor(unit), 5.0), 0.5);
    color += vec3(0.4, 0.8, 1.0) * tick * step(fragCoord.x, (12.0 + 16.0 * longer) * iResolution.y / 600.0)
           * step(4.0, fragCoord.x) * min(mando4 * 2.0, 1.0) * 0.55;

    fragColor = vec4(hueTurn(color) * (0.35 + level) * mix(0.35, 1.0, iCamera.x), 1.0);
}
