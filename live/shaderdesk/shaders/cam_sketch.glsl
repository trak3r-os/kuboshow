// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Sketch
// Mando: 1 = Line weight
// Mando: 2 = Hatching
// Mando: 3 = Tremble
// Mando: 4 = Coloured chalk
// A living chalk drawing on a black board: double outlines and cross hatching that follow you,
// redrawn eight times a second like a hand made cartoon.
// The outlines are found at half size in buffer A; the screen adds the hatching and the grain of the chalk.
//! comun
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
// The hand that shakes: a new position eight times a second.
vec2 newSeed(float time) {
    float frame = floor(mod(time, 100.0) * 8.0);
    return vec2(mod(frame * 17.31, 41.0), mod(frame * 9.77, 37.0));
}
// Smooth shaking made of sines: much cheaper than noise on the Pi.
vec2 shake(vec2 p, vec2 s) {
    return 0.25 * (sin(p.yx * 0.11 + s) + sin((p.x + p.y) * vec2(0.047, -0.031) * 3.0 + s.yx * 2.7));
}
//! pasada A
//! iChannel0 = camera
// rgb = colour around here, a = chalk of the outlines. Only the lower left quarter is used: the picture at half size.
vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
// Outline strength from two differences of brightness and cut-out.
float outline(vec4 a, vec4 b, vec4 c, vec4 d) {
    float g = length(vec2(lum(a.rgb) * a.a - lum(b.rgb) * b.a, lum(c.rgb) * c.a - lum(d.rgb) * d.a));
    float s = length(vec2(a.a - b.a, c.a - d.a));
    return max(smoothstep(0.07, 0.22, g), smoothstep(0.30, 0.90, s));
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    if (any(greaterThan(fragCoord, 0.5 * iResolution.xy + 2.0))) {
        fragColor = vec4(0.0);
        return;
    }
    float px = iResolution.y / 600.0;
    vec2 uv = 2.0 * fragCoord / iResolution.xy, p = 2.0 * fragCoord / px;
    vec2 seed = newSeed(iTime);
    float amp = mando3 * (7.0 + 8.0 * iOnset1);
    vec2 j1 = shake(p, seed), j2 = shake(p * 0.7, seed.yx + 2.0);
    vec2 e = (1.0 + 2.4 * mando1) * px / iResolution.xy;

    // First stroke: the four corners. Second, thinner and shaken apart: a cross of three reads.
    vec2 u = uv + j1 * amp * px / iResolution.xy, w = uv + j2 * amp * 2.0 * px / iResolution.xy;
    vec4 a = see(u + e), b = see(u - e), k = see(u + vec2(e.x, -e.y)), d = see(u + vec2(-e.x, e.y));
    float first = outline(a, b, k, d);
    vec4 o = see(w), r = see(w + vec2(e.x, 0.0) * 1.6), t = see(w + vec2(0.0, e.y) * 1.6);
    float second = outline(r, o, t, o);
    fragColor = vec4(0.25 * (a.rgb + b.rgb + k.rgb + d.rgb), max(first, second * 0.7));
}
//! pasada Image
//! iChannel0 = camera
//! iChannel1 = buffer:A filtro=lineal
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
// Parallel chalk lines, a bit wavy and broken.
float hatch(vec2 p, vec2 dir, float gap, float seed) {
    float across = dot(p, vec2(-dir.y, dir.x)) / gap;
    float along = dot(p, dir);
    float n = floor(across);
    float d = abs(fract(across) - 0.5 + 0.11 * sin(along * 0.05 + n * 2.3 + seed));
    float broken = 0.35 + 0.65 * smoothstep(-0.75, -0.25, sin(along * 0.045 + n * 5.1 + seed * 3.0));
    return smoothstep(0.24, 0.08, d) * broken;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = iResolution.y / 600.0;
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = fragCoord / px;                                    // 600 rows
    vec2 seed = newSeed(iTime);
    float amp = mando3 * (7.0 + 8.0 * iOnset1);
    vec2 j1 = shake(p, seed);
    vec4 c = texture(iChannel1, 0.5 * uv);
    float light = lum(c.rgb);
    float inside = iCamera.y > 0.5 ? smoothstep(0.3, 0.7, camera(clamp(uv, 0.002, 0.998)).a) : 1.0;

    // Chalk adds light: the brighter the place, the more layers of hatching.
    float tone = 0.0;
    if (inside > 0.0 && light > 0.24) {                         // the black board costs nothing
        vec2 q = p + j1 * amp * 1.4;
        float gap = mix(14.0, 7.0, mando2);
        tone += hatch(q, vec2(0.707, 0.707), gap, 1.0 + seed.x) * smoothstep(0.24, 0.36, light) * 0.55;
        tone += hatch(q, vec2(0.819, -0.574), gap * 1.05, 5.0 + seed.y) * smoothstep(0.46, 0.60, light) * 0.62;
        if (light > 0.66) tone += hatch(q, vec2(0.985, 0.174), gap * 0.62, 9.0) * smoothstep(0.66, 0.82, light) * 0.75;
        tone *= smoothstep(0.0, 0.3, mando2) * inside * (iCamera.y > 0.5 ? 1.0 : 0.7);
    }

    float line = c.a;
    float grain = 0.60 + 0.60 * hash(floor(p * 0.5) + seed);
    float chalk = clamp((line * 1.25 + tone * (1.0 - line)) * grain, 0.0, 1.0);

    // White at rest; the knob takes the chalks from the box that match the picture.
    float high = max(c.r, max(c.g, c.b)), low = min(c.r, min(c.g, c.b));
    vec3 pure = clamp((c.rgb - low * 0.85) / max(high - low * 0.85, 0.08), 0.0, 1.0);
    vec3 own = mix(vec3(1.0), pure, smoothstep(0.06, 0.22, high - low));
    own = mix(own, vec3(0.45, 0.70, 1.0), (1.0 - smoothstep(0.10, 0.25, high)) * 0.8);
    vec3 ink = mix(vec3(0.96, 0.97, 1.0), own, smoothstep(0.1, 0.85, mando4));

    vec3 color = ink * chalk * (1.0 + 0.15 * iBand1);
    fragColor = vec4(clamp(turnHue(color) * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
