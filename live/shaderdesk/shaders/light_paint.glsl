// Autor: KuboShow Live team
// Licencia: MIT
// Título: Light Paint
// Mando: 1 = Brush size
// Mando: 2 = Rise
// Mando: 3 = Trail length
// Mando: 4 = Background
// Fingers on the /touch page paint strokes of light that glow, drift upwards and are gone in about 8 s. Each phone
// paints in its own colour. After 20 s without fingers a ghost draws slow curves.
//! comun
uniform vec4 iTouch[8];         // x, y (pixels), pressure, hue of that phone
uniform vec2 iTouchFrom[8];     // where each finger was on the previous frame

vec3 pick(float h) { return clamp(abs(fract(h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }

// The ghost's curve, in picture heights.
vec2 wander(float t) {
    float wide = iResolution.x / iResolution.y;
    return vec2(wide * (0.5 + 0.38 * sin(t * 0.61) * cos(t * 0.13)), 0.5 + 0.3 * sin(t * 0.97 + 1.3));
}
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
// rgb = light, a = seconds since anybody touched (the same in every pixel).
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 q = fragCoord / iResolution.y;
    float dt = clamp(iTimeDelta, 0.0, 0.05);
    float sway = (sin(uv.y * 13.0 + iTime * 1.7) + sin(uv.y * 31.0 - iTime * 1.1)) * 0.004 * dt;
    vec4 old = texture(iChannel0, uv - vec2(sway, (0.012 + 0.07 * mando2) * dt));
    float held = 0.0;
    for (int i = 0; i < 8; i++) held = max(held, iTouch[i].z);
    float idle = held > 0.0 ? 0.0 : min((iFrame == 0 ? 16.0 : old.a) + dt, 24.0);
    vec3 light = max(old.rgb * exp(-dt * mix(0.8, 0.2, mando3)) - 0.02 * dt, 0.0);
    float radius = 0.012 + 0.032 * mando1;
    for (int i = 0; i < 9; i++) {                       // eight fingers and the ghost
        vec2 a, b;
        float press, tint;
        if (i < 8) {
            press = iTouch[i].z;
            a = iTouchFrom[i] / iResolution.y;
            b = iTouch[i].xy / iResolution.y;
            tint = iTouch[i].w;
        } else {
            press = 0.8 * clamp(idle - 20.0, 0.0, 1.0);
            a = wander(iTime - dt);
            b = wander(iTime);
            tint = hue + iTime * 0.025;
        }
        if (press <= 0.0) continue;
        vec2 ab = b - a, ap = q - a;
        vec2 off = ap - ab * clamp(dot(ap, ab) / max(dot(ab, ab), 1e-7), 0.0, 1.0);
        float r = radius * (0.6 + 0.4 * press);
        light = max(light, (pick(tint) * 0.92 + 0.08) * (1.5 * press * exp(-dot(off, off) / (r * r))));
    }
    fragColor = vec4(light, idle);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = fragCoord / iResolution.y;
    vec3 light = texture(iChannel0, uv).rgb;
    // The glow around the strokes: eight reads on two rings.
    vec2 o = vec2(iResolution.y / iResolution.x, 1.0) * 0.022;
    vec3 glow = texture(iChannel0, uv + vec2(o.x, 0.0)).rgb + texture(iChannel0, uv - vec2(o.x, 0.0)).rgb
              + texture(iChannel0, uv + vec2(0.0, o.y)).rgb + texture(iChannel0, uv - vec2(0.0, o.y)).rgb;
    vec3 far = texture(iChannel0, uv + o * 1.9).rgb + texture(iChannel0, uv - o * 1.9).rgb
             + texture(iChannel0, uv + o * vec2(1.9, -1.9)).rgb + texture(iChannel0, uv - o * vec2(1.9, -1.9)).rgb;
    light += glow * 0.17 + far * 0.09;
    float core = smoothstep(0.75, 1.5, max(light.r, max(light.g, light.b)));
    // A slow night sky behind, so that the wall is never black.
    float t = iTime * 0.09;
    float w = sin(p.x * 2.1 + t * 3.0 + sin(p.y * 1.9 - t * 2.0)) * sin(p.y * 2.6 - t + sin(p.x * 1.4 + t));
    vec3 sky = mix(vec3(0.015, 0.025, 0.09), vec3(0.07, 0.03, 0.15), 0.5 + 0.5 * w);
    sky += vec3(0.0, 0.07, 0.09) * smoothstep(0.2, 1.0, sin(p.x * 1.3 - p.y * 3.1 + t * 4.0 + w * 2.0));
    sky *= (0.6 + 2.0 * mando4) * (1.0 - 0.3 * length(uv - 0.5));
    vec3 color = 1.0 - exp(-light * 1.7);
    color = mix(color, vec3(1.0), core * 0.55);
    color += sky * (1.0 - color);
    fragColor = vec4(color * min(1.0, 0.3 + level), 1.0);
}
