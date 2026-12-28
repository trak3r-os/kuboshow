// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Silhouette
// Mando: 1 = Figure colour
// Mando: 2 = Scenery speed
// Mando: 3 = Echoes
// Mando: 4 = Sun rays
// A flat black figure dances in front of a huge striped sun and a gradient that moves, with coloured
// echoes trailing behind, like a title sequence. Turn knob 1 up to paint the figure.
//! iChannel0 = camera
//! iChannel1 = camera:flow
//! iChannel2 = camera:past

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}

vec3 scenery(vec2 p, float uvy) {
    float t = iTime * (0.2 + 1.6 * mando2);
    float y = uvy + 0.06 * sin(p.x * 2.3 + t * 0.5) + 0.04 * sin(p.x * 4.1 - t * 0.33);
    vec3 col = mix(vec3(1.0, 0.72, 0.02), vec3(1.0, 0.24, 0.12), smoothstep(0.02, 0.36, y));
    col = mix(col, vec3(0.88, 0.02, 0.42), smoothstep(0.32, 0.64, y));
    col = mix(col, vec3(0.20, 0.02, 0.45), smoothstep(0.62, 1.02, y));

    vec2 s = p - vec2(0.0, 0.50);
    float r = length(s), a = atan(s.y, s.x + 1e-5);
    float rays = smoothstep(-0.12, 0.12, sin(a * 14.0 - t * 0.9));
    col += vec3(1.0, 0.55, 0.20) * rays * mando4 * 0.34 * smoothstep(0.34, 0.60, r);

    float radius = 0.36 + 0.025 * iBand1;
    float low = clamp((0.56 - p.y) / 0.45, 0.0, 1.0);                       // slits widen towards the bottom
    float slit = step(fract(p.y * 16.0 - t * 0.6), low * 0.62);
    float sun = smoothstep(radius + 0.003, radius - 0.003, r) * (1.0 - slit);
    col = mix(col, mix(vec3(1.0, 0.45, 0.25), vec3(1.0, 0.97, 0.62), smoothstep(0.2, 0.85, p.y)), sun);
    col += vec3(1.0, 0.5, 0.2) * exp(-max(r - radius, 0.0) * 9.0) * (1.0 - sun) * 0.22;
    return col;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y);
    vec3 col = hueShift(scenery(p, uv.y)) * (0.55 + 0.45 * iCamera.x);
    vec4 c = camera(uv);

    float k = clamp((mando1 - 0.6) / 0.4, 0.0, 1.0);
    vec3 paint = 0.55 + 0.45 * cos(6.2831853 * (k * 0.8 + vec3(0.55, 0.88, 0.22)));
    vec3 ink = mix(vec3(0.0), paint, smoothstep(0.55, 0.64, mando1));

    float figure;
    if (iCamera.y > 0.5) {
        float side = 0.075 * mando3;
        float second = cameraPast(uv + vec2(side * 1.9, 0.0), 0.28).a;
        float first = cameraPast(uv - vec2(side, 0.0), 0.14).a;
        float show = smoothstep(0.0, 0.15, mando3);
        col = mix(col, hueShift(vec3(0.10, 0.85, 0.95)), second * show * 0.9);
        col = mix(col, hueShift(vec3(1.0, 0.95, 0.85)), first * show * 0.9);
        figure = c.a;
    } else {
        // No cut-out: a two tone poster of the whole picture; what moves turns dark more readily.
        vec2 e = vec2(0.004 / aspect, 0.004);
        float l = 0.25 * (luma(camera(uv + e).rgb) + luma(camera(uv - e).rgb)
                        + luma(camera(uv + vec2(e.x, -e.y)).rgb) + luma(camera(uv + vec2(-e.x, e.y)).rgb));
        l -= 0.22 * cameraSoft(uv);
        figure = smoothstep(0.30, 0.22, l) * c.a;
        float shade = smoothstep(0.54, 0.34, l);
        col = mix(col, col * vec3(0.42, 0.22, 0.42), shade * iCamera.x);
        col = mix(col, vec3(1.0, 0.94, 0.80), smoothstep(0.66, 0.80, l) * 0.6);
    }
    col = mix(col, ink, figure);
    fragColor = vec4(col, 1.0);
}
