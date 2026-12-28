// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Invisible
// Mando: 1 = Refraction
// Mando: 2 = Shimmer
// Mando: 3 = Real background
// Mando: 4 = Cloak failure
// A cloaked hunter: the person is only a bend in the background, with a faint glint on the edges.
// With a learnt background it bends the real room (knob 3 up); otherwise a glowing neon pattern.
//! iChannel0 = camera
//! iChannel1 = camera:flow
//! iChannel2 = camera:plate

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}

// Neon pattern behind the cloak: a grid and slow rings, each colour bent a little differently.
vec3 pattern(vec2 p, vec2 b) {
    float t = iTime;
    vec2 sway = vec2(0.35 * sin(p.y * 2.0 + t * 0.3), t * 0.12);
    vec2 pg = p + b;
    vec4 gx = abs(fract(vec4(p.x + b.x * 0.85, pg.x, p.x + b.x * 1.2, 0.0) * 7.5 + sway.x) - 0.5);
    vec4 gy = abs(fract(vec4(p.y + b.y * 0.85, pg.y, p.y + b.y * 1.2, 0.0) * 7.5 + sway.y) - 0.5);
    vec3 grid = smoothstep(0.38, 0.47, max(gx.xyz, gy.xyz));
    float rings = smoothstep(0.30, 0.05, abs(fract(length(pg - vec2(0.0, 0.55)) * 5.4 - t * 0.25) - 0.5));
    vec3 teal = vec3(0.02, 0.85, 0.62), blue = vec3(0.05, 0.28, 1.0), red = vec3(1.0, 0.20, 0.05);
    vec3 ink = mix(teal, blue, 0.5 + 0.5 * sin(pg.x * 2.4 + t * 0.21));
    ink = mix(ink, red, smoothstep(0.55, 1.0, sin(pg.y * 2.7 - pg.x * 1.1 - t * 0.35)));
    return ink * (grid * (0.62 + 0.3 * iBand1) + 0.035) + ink.gbr * rings * 0.18 * (1.0 + iBand2);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    bool cut = iCamera.y > 0.5;

    bool real = iCameraClock.z > 0.5 && mando3 > 0.25;      // a learnt background, and wanted

    vec4 c = camera(uv);
    float soft = cameraSoft(uv);
    vec2 e = vec2(0.016 / aspect, 0.016);
    vec4 l = camera(uv - vec2(e.x, 0.0)), r = camera(uv + vec2(e.x, 0.0));
    vec4 d = camera(uv - vec2(0.0, e.y)), u = camera(uv + vec2(0.0, e.y));

    vec2 slope, edge;
    float body;
    if (cut) {
        slope = vec2(r.a * (0.65 + 0.7 * luma(r.rgb)) - l.a * (0.65 + 0.7 * luma(l.rgb)),
                     u.a * (0.65 + 0.7 * luma(u.rgb)) - d.a * (0.65 + 0.7 * luma(d.rgb)));
        edge = vec2(r.a - l.a, u.a - d.a);
        body = c.a;
    } else {
        slope = vec2(luma(r.rgb) - luma(l.rgb), luma(u.rgb) - luma(d.rgb)) * 1.5;
        edge = slope * (0.3 + 1.4 * smoothstep(0.05, 0.3, soft));
        body = smoothstep(0.06, 0.35, soft) * iCamera.x;
    }

    float strength = 0.40 + 1.2 * mando1;
    vec2 flow = clamp(cameraFlow(uv), -1.0, 1.0);
    vec2 wave = vec2(sin(uv.y * 55.0 + iTime * 6.0), sin(uv.x * 45.0 - iTime * 5.0));
    vec2 bend = -slope * 0.055 + body * (vec2(0.030, 0.018) + wave * 0.004 * (0.3 + 1.4 * mando2) - flow * 0.035);
    bend *= strength;

    vec3 col;
    if (real) {
        col.r = cameraPlate(uv + bend * 0.85).r;
        col.g = cameraPlate(uv + bend).g;
        col.b = cameraPlate(uv + bend * 1.18).b;
        col *= 0.82 + body * 0.16 + dot(slope, vec2(0.10, -0.14));    // lit like glass
    } else {
        vec2 p = vec2((uv.x - 0.5) * aspect, uv.y), b = bend * vec2(aspect, 1.0);
        col = hueShift(pattern(p, b)) * (1.0 + body * 0.45) * (0.45 + 0.55 * iCamera.x);
    }

    // The glint along the outline, in shifting colours.
    float rim = min(length(edge), 1.0);
    vec3 sheen = 0.6 + 0.4 * cos(iTime * 1.7 + uv.y * 11.0 + vec3(0.0, 2.1, 4.2));
    float pulse = 0.65 + 0.35 * sin(uv.y * 24.0 - iTime * 5.0);
    col += sheen * rim * rim * mando2 * pulse * (0.75 + 0.9 * iBand3);

    // Now and then, and on a hit, the cloak fails and the person shows through in bands.
    float fail = smoothstep(1.0 - 0.45 * mando4, 1.0, sin(iTime * 0.9) * sin(iTime * 2.3)) + iOnset1 * mando4;
    float bands = step(0.45, fract(uv.y * 13.0 - iTime * 1.5));
    col = mix(col, vec3(0.15, 1.0, 0.55) * luma(c.rgb) * 1.4 + c.rgb * 0.35, clamp(fail, 0.0, 1.0) * bands * body * 0.85);

    fragColor = vec4(col, 1.0);
}
