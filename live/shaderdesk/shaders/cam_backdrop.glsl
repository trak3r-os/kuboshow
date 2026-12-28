// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Backdrop
// Mando: 1 = Scene
// Mando: 2 = Scene speed
// Mando: 3 = Scene light
// Mando: 4 = Person size
// The person in front of a painted world chosen with knob 1: deep space, under the sea, a sunset with
// palm trees or a disco. Without a cut-out the picture hangs in it inside a glowing frame.
//! iChannel0 = camera

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}

vec3 space(vec2 p, float t) {
    vec3 col = vec3(0.0);
    // Two clouds of gas.
    float cloud = noise(p * 2.3 + vec2(t * 0.04, 0.0)) * 0.65 + noise(p * 5.5 - vec2(0.0, t * 0.05)) * 0.35;
    float band = smoothstep(0.75, 0.0, abs(p.y - 0.55 - p.x * 0.35));
    col += mix(vec3(0.45, 0.02, 0.55), vec3(0.0, 0.25, 0.65), smoothstep(-0.5, 0.5, p.x)) * band * smoothstep(0.35, 0.85, cloud);
    for (int i = 0; i < 2; i++) {
        float n = float(i);
        vec2 q = p * (13.0 + 14.0 * n) + vec2(t * (0.5 + 0.4 * n), t * 0.1);
        vec2 cell = floor(q);
        float h = hash(cell + n * 7.0);
        vec2 f = fract(q) - 0.5 - (vec2(hash(cell + 3.1), hash(cell + 8.7)) - 0.5) * 0.6;
        float star = smoothstep(0.20 - 0.07 * n, 0.0, length(f)) * step(0.72, h);
        col += mix(vec3(0.7, 0.8, 1.0), vec3(1.0, 0.85, 0.6), fract(h * 9.0)) * star * (1.1 + 0.5 * sin(t * 2.0 + h * 40.0));
    }
    // A planet with a ring.
    vec2 m = p - vec2(-0.40, 0.73);
    float r = length(m) / 0.17;
    float lit = clamp(0.55 + dot(m / 0.17, vec2(-0.7, 0.55)), 0.04, 1.0);
    vec3 ball = mix(vec3(0.95, 0.40, 0.12), vec3(1.0, 0.75, 0.35), 0.5 + 0.5 * sin(m.y * 90.0 + m.x * 20.0)) * lit;
    col = mix(col, ball, smoothstep(1.02, 0.98, r));
    vec2 rr = mat2(0.94, 0.34, -0.34, 0.94) * m;
    float ring = length(vec2(rr.x, rr.y * 3.6)) / 0.17;
    float front = step(rr.y, 0.0) + step(1.02, r);
    col = mix(col, vec3(0.55, 0.80, 1.0), smoothstep(0.10, 0.04, abs(ring - 1.55)) * min(front, 1.0) * 0.9);
    return col;
}

vec3 underwater(vec2 p, float t) {
    vec3 col = mix(vec3(0.0, 0.015, 0.08), vec3(0.0, 0.42, 0.55), smoothstep(0.0, 1.1, p.y));
    // Shafts of light from the surface.
    float a = (p.x - 0.15) / (1.45 - p.y);
    float shaft = sin(a * 17.0 + t * 0.6) * 0.5 + sin(a * 29.0 - t * 0.83) * 0.35 + sin(a * 7.0 + t * 0.3) * 0.3;
    col += vec3(0.15, 0.75, 0.70) * smoothstep(0.15, 0.95, shaft) * smoothstep(0.0, 1.0, p.y) * (0.45 + 0.3 * iBand1);
    // Caustics on the sand.
    float sand = 0.15 + 0.035 * sin(p.x * 4.0) + 0.02 * sin(p.x * 11.0 + 1.0);
    if (p.y < sand) {
        vec2 q = vec2(p.x * 9.0, p.y * 26.0);
        q += vec2(sin(q.y * 0.7 + t * 1.1), sin(q.x * 0.9 - t * 0.9));
        float web = pow(1.0 - abs(sin(q.x) * sin(q.y * 0.8)), 6.0);
        col = vec3(0.05, 0.13, 0.13) + vec3(0.15, 0.55, 0.45) * web * 0.6;
    }
    // Weeds swaying at both sides.
    float x = abs(p.x);
    float sway = sin(p.y * 7.0 - t * 1.4 + p.x * 9.0) * 0.022 * p.y * 2.0;
    float blade = abs(fract((p.x + sway) * 11.0) - 0.5);
    float top = 0.20 + 0.30 * hash(vec2(floor((p.x + sway) * 11.0), 4.0));
    float weed = smoothstep(0.24, 0.18, blade) * smoothstep(top, top - 0.08, p.y) * smoothstep(0.34, 0.45, x);
    col = mix(col, vec3(0.0, 0.10, 0.04), weed);
    // Bubbles.
    vec2 b = vec2(p.x * 9.0 + 0.3 * sin(p.y * 9.0 + t * 2.0), p.y * 9.0 - t * 1.5);
    vec2 cell = floor(b);
    float h = hash(cell);
    float r = length(fract(b) - 0.5 - (vec2(hash(cell + 2.0), hash(cell + 5.0)) - 0.5) * 0.4);
    float size_ = 0.08 + 0.18 * fract(h * 17.0);
    col += vec3(0.55, 0.90, 1.0) * smoothstep(0.06, 0.0, abs(r - size_)) * step(0.88, h) * 0.8;
    return col;
}

// A palm: trunk bent towards `lean`, fronds as arcs that droop from the crown.
float palm(vec2 p, vec2 foot, float height, float lean, float t) {
    float h = (p.y - foot.y) / height;
    float cx = foot.x + lean * h * h;
    float trunk = step(abs(p.x - cx), 0.026 - 0.014 * clamp(h, 0.0, 1.0) + 0.004 * step(0.6, fract(h * 13.0)))
                * step(0.0, h) * step(h, 1.0);
    vec2 q = p - vec2(foot.x + lean, foot.y + height);
    q.x += sin(t * 0.9 + foot.x * 9.0) * 0.012 * length(q) * 5.0;
    if (dot(q, q) > 0.09) return trunk;
    float shape = max(trunk, step(length(q), 0.032));
    for (int i = 0; i < 5; i++) {
        float n = float(i);
        float dir = i < 3 ? -1.0 : 1.0;
        float len = 0.20 + 0.04 * fract(n * 0.37);
        float rise = i == 0 || i == 3 ? 0.45 : i == 1 || i == 4 ? 1.25 : -0.15;
        float u = q.x * dir / len;
        if (u < 0.0 || u > 1.0) continue;
        float spine = len * (rise * u - (rise * 0.65 + 0.55) * u * u);
        float fat = 0.050 * sin(3.14159 * min(u * 0.92 + 0.06, 1.0));
        float below = spine - q.y;
        float teeth = 0.45 + 0.55 * abs(fract(u * 9.0) - 0.5) * 2.0;
        shape = max(shape, step(-0.008, below) * step(below, fat * teeth));
    }
    return shape;
}

vec3 sunset(vec2 p, float t) {
    float horizon = 0.27;
    vec3 col = mix(vec3(1.0, 0.55, 0.08), vec3(0.95, 0.12, 0.30), smoothstep(horizon, 0.56, p.y));
    col = mix(col, vec3(0.12, 0.02, 0.32), smoothstep(0.50, 1.0, p.y));
    vec2 s = p - vec2(0.05, 0.46);
    float r = length(s);
    float slit = step(fract(p.y * 17.0 - t * 0.35), clamp((0.47 - p.y) * 3.2, 0.0, 0.6));
    float sun = smoothstep(0.252, 0.248, r) * (1.0 - slit);
    col += vec3(1.0, 0.45, 0.10) * exp(-max(r - 0.25, 0.0) * 8.0) * 0.30;
    col = mix(col, mix(vec3(1.0, 0.50, 0.12), vec3(1.0, 0.95, 0.55), smoothstep(0.30, 0.70, p.y)), sun);
    if (p.y < horizon) {
        float depth = horizon - p.y;
        col = mix(vec3(0.30, 0.03, 0.22), vec3(0.015, 0.0, 0.06), smoothstep(0.0, 0.2, depth));
        float wave = sin(1.6 / (depth + 0.025) + t * 1.8) * sin(p.x * 26.0 / (1.0 + depth * 6.0) + t);
        float road = smoothstep(0.24, 0.04, abs(p.x - 0.05) - depth * 0.35);
        col += vec3(1.0, 0.52, 0.10) * smoothstep(0.15, 0.55, wave) * road * (0.9 + 0.5 * iBand1);
    }
    float shore = 0.075 + 0.05 * smoothstep(0.25, 0.65, abs(p.x));
    float dark = step(p.y, shore);
    if (p.x < -0.22) dark = max(dark, palm(p, vec2(-0.60, 0.08), 0.66, 0.11, t));
    if (p.x > 0.22) dark = max(dark, palm(p, vec2(0.62, 0.08), 0.50, -0.09, t));
    else if (p.x < -0.22) dark = max(dark, palm(p, vec2(-0.47, 0.08), 0.26, -0.05, t));
    return col * (1.0 - dark);
}

vec3 disco(vec2 p, float t) {
    float horizon = 0.36;
    float beat = floor(t * 2.0);
    vec3 col;
    if (p.y < horizon) {
        // The lit floor, in perspective.
        float z = 0.16 / (horizon - p.y + 0.015);
        vec2 g = vec2(p.x * z * 4.2, z * 4.2 + 0.5);
        vec2 cell = floor(g);
        float h = hash(cell + mod(beat, 50.0) * 0.73);
        vec3 paint = 0.5 + 0.5 * cos(6.2831853 * (floor(h * 6.0) / 6.0 + vec3(0.0, 0.33, 0.67)));
        vec2 f = abs(fract(g) - 0.5);
        float tile = smoothstep(0.48, 0.44, max(f.x, f.y));
        col = paint * tile * (0.12 + 0.88 * step(0.45, fract(h * 7.0))) * smoothstep(9.0, 2.0, z) * (0.85 + 0.6 * iBand1);
    } else {
        // Coloured squares on the back wall.
        vec2 g = vec2(p.x * 7.0, (p.y - horizon) * 7.0);
        float h = hash(floor(g) + mod(beat, 37.0) * 1.31);
        vec3 paint = 0.5 + 0.5 * cos(6.2831853 * (fract(h * 5.0) + vec3(0.0, 0.33, 0.67)));
        vec2 f = abs(fract(g) - 0.5);
        col = paint * smoothstep(0.46, 0.40, max(f.x, f.y)) * step(0.80, h) * (0.45 + 0.4 * iBand2) + vec3(0.02, 0.0, 0.06);
        // Specks of the mirror ball turning around it.
        vec2 m = p - vec2(0.0, 0.83);
        float r = length(m), a = atan(m.y, m.x + 1e-5);
        vec2 sq = vec2(a * 3.8197 + t * 0.35, r * 9.0);
        float speck = smoothstep(0.26, 0.10, length(fract(sq) - 0.5)) * step(0.55, hash(mod(floor(sq), 24.0)));
        col += vec3(0.75, 0.85, 1.0) * speck * step(0.16, r) * 0.7;
        // The ball.
        if (r < 0.11) {
            float lon = asin(clamp(m.x / max(sqrt(max(0.0121 - m.y * m.y, 1e-5)), 1e-3), -1.0, 1.0));
            vec2 facet = vec2(lon * 4.5 + t * 0.9, m.y * 55.0);
            float k = hash(mod(floor(facet), 41.0));
            vec2 e = abs(fract(facet) - 0.5);
            col = vec3(0.25, 0.30, 0.45) + vec3(0.8) * step(0.6, fract(k + t * 0.4)) + vec3(0.3, 0.0, 0.3) * k;
            col *= smoothstep(0.5, 0.38, max(e.x, e.y)) * (1.0 - 0.6 * r / 0.11) + 0.1;
        }
        col += vec3(0.6) * step(abs(m.x), 0.0025) * step(0.11, m.y);
    }
    return col;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y);
    float t = mod(iTime * (0.2 + 1.6 * mando2), 600.0);
    int scene = int(clamp(mando1 * 4.0 + 0.1, 0.0, 3.5));    // a knob left near the middle stays on the sunset
    vec3 back = scene == 0 ? space(p, t) : scene == 1 ? underwater(p, t) : scene == 2 ? sunset(p, t) : disco(p, t);
    // The colour each world throws on whoever is in it.
    vec3 light = scene == 0 ? vec3(0.45, 0.55, 1.0) : scene == 1 ? vec3(0.10, 0.85, 0.90)
               : scene == 2 ? vec3(1.0, 0.45, 0.15) : 0.55 + 0.45 * cos(t * 3.14159 + vec3(0.0, 2.1, 4.2));
    back = hueShift(back) * (0.6 + 0.4 * iCamera.x);
    light = hueShift(light);

    bool cut = iCamera.y > 0.5;
    float scale = 0.60 + 0.70 * mando4;
    if (!cut) scale = min(scale, 0.98);           // the frame stays inside the scene
    vec2 s = vec2((uv.x - 0.5) / scale + 0.5, cut ? uv.y / scale : (uv.y - 0.5) / scale + 0.5);
    if (scene == 1) s += vec2(sin(uv.y * 24.0 + t * 2.0), sin(uv.x * 19.0 + t * 1.6)) * 0.0035;     // seen through water
    vec4 c = camera(s);
    float amount = mando3 * 2.0;

    vec3 color;
    if (cut) {
        // Light from the scene on the body and along its edge, on the side the light is.
        vec2 from = scene == 2 ? vec2(0.05 - p.x, 0.46 - p.y) : vec2(-p.x, 0.95 - p.y);
        from = normalize(from + vec2(0.0, 1e-3)) * 0.012;
        float rim = max(c.a - camera(s + vec2(from.x / aspect, from.y) / scale).a, 0.0);
        vec3 skin = c.rgb * mix(vec3(1.0), light * 0.8 + 0.45, min(amount, 1.4) * 0.55);
        skin += light * rim * amount * 0.9;
        color = mix(back, min(skin, vec3(1.0)), c.a);
    } else {
        // A framed picture floating in the scene.
        vec2 d = abs(vec2((s.x - 0.5) * aspect, s.y - 0.5)) - vec2(0.41 * aspect, 0.39) + 0.10;
        float sd = (length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - 0.10) * scale;
        float window_ = smoothstep(0.004, -0.004, sd) * step(0.01, c.a) * iCamera.x;
        vec3 skin = c.rgb * mix(vec3(1.0), light * 0.8 + 0.45, min(amount, 1.4) * 0.40);
        color = back * (1.0 - 0.7 * exp(-max(sd, 0.0) * 18.0) * iCamera.x);
        color = mix(color, skin, window_);
        color += light * (smoothstep(0.012, 0.004, abs(sd)) + exp(-abs(sd) * 40.0) * 0.45) * (0.8 + 0.5 * iBand1) * iCamera.x;
    }
    fragColor = vec4(color, 1.0);
}
