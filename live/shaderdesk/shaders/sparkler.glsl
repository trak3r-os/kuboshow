// Autor: KuboShow Live team
// Licencia: MIT
// Título: Sparkler
// Mando: 1 = Reach
// Mando: 2 = Sparks
// Mando: 3 = Embers
// Mando: 4 = Stars
// Sparks fly from every finger on the /touch page and leave glowing embers that fall. After 20 s without fingers a
// ghost waves one around.
//! comun
uniform vec4 iTouch[8];         // x, y (pixels), pressure, hue of that phone
uniform vec2 iTouchFrom[8];     // where each finger was on the previous frame

vec3 pick(float h) { return clamp(abs(fract(h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
float hash(float n) { return fract(sin(n * 91.7) * 43758.5453); }
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
// rgb = light, a = seconds since anybody touched (the same in every pixel).
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 q = fragCoord / iResolution.y;
    float wide = iResolution.x / iResolution.y;
    float dt = clamp(iTimeDelta, 0.0, 0.05);
    vec4 old = texture(iChannel0, uv + vec2(0.0, 0.09 * dt));
    float held = 0.0;
    for (int i = 0; i < 8; i++) held = max(held, iTouch[i].z);
    float idle = held > 0.0 ? 0.0 : min((iFrame == 0 ? 17.0 : old.a) + dt, 24.0);
    vec3 light = max(old.rgb * exp(-dt * mix(6.0, 1.2, mando3)) - 0.03 * dt, 0.0);
    float reach = 0.09 + 0.24 * mando1;
    float sectors = floor(20.0 + 50.0 * mando2);
    for (int i = 0; i < 9; i++) {                       // eight fingers and the ghost
        vec2 a, b;
        float press, tint;
        if (i < 8) {
            press = iTouch[i].z;
            a = iTouchFrom[i] / iResolution.y;
            b = iTouch[i].xy / iResolution.y;
            tint = iTouch[i].w;
        } else {
            press = clamp(idle - 20.0, 0.0, 1.0);
            float t = iTime * 0.8;
            b = vec2(wide * (0.5 + 0.34 * sin(t) * cos(t * 0.31)), 0.55 + 0.25 * sin(t * 1.9));
            a = b;
            tint = hue + iTime * 0.04;
        }
        if (press <= 0.0) continue;
        vec2 ab = b - a, ap = q - a;
        vec2 d = ap - ab * clamp(dot(ap, ab) / max(dot(ab, ab), 1e-7), 0.0, 1.0);
        float r = length(d);
        if (r > reach * 1.25) continue;
        light = max(light, vec3(1.0, 0.86, 0.55) * press * exp(-r * r / 0.00018) * 1.4);
        d.y += 1.3 * r * r;                             // the sparks bend down as they fly
        float turn = (atan(d.y, d.x) / 6.2831853 + 0.5) * sectors;
        float n = floor(turn) + float(i) * 131.0;
        float one = hash(n), two = hash(n + 0.53);
        float life = fract(iTime * (1.3 + 1.7 * one) + two);
        float across = (fract(turn) - 0.5 - (two - 0.5) * 0.7) * 6.2831853 / sectors * r;
        float streak = smoothstep(0.0065, 0.001, abs(across))
                     * smoothstep(0.06, 0.0, abs(r - life * reach * (0.35 + 0.9 * one)));
        light = max(light, mix(vec3(1.0, 0.95, 0.75), pick(tint), smoothstep(0.05, 0.45, life))
                           * streak * press * (1.6 - life));
    }
    fragColor = vec4(light, idle);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = fragCoord / iResolution.y;
    vec2 o = vec2(iResolution.y / iResolution.x, 1.0) * 0.012;
    vec3 light = texture(iChannel0, uv).rgb;
    light += (texture(iChannel0, uv + o).rgb + texture(iChannel0, uv - o).rgb
              + texture(iChannel0, uv + o * vec2(2.2, -2.2)).rgb + texture(iChannel0, uv - o * vec2(2.2, -2.2)).rgb) * 0.16;
    // A deep blue night with a few twinkling stars, so that the wall is never black.
    vec3 sky = mix(vec3(0.11, 0.05, 0.16), vec3(0.015, 0.03, 0.11), uv.y)
             + vec3(0.06, 0.03, 0.08) * (0.5 + 0.5 * sin(p.x * 2.3 + iTime * 0.2 + sin(p.y * 3.1 - iTime * 0.15)));
    vec2 spot = floor(p * 26.0);
    float seed = hash(spot.x + spot.y * 57.0);
    vec2 in_ = fract(p * 26.0) - 0.5 - (vec2(hash(seed + 0.1), hash(seed + 0.2)) - 0.5) * 0.6;
    float star = step(1.0 - 0.13 * mando4, seed) * smoothstep(0.14, 0.0, length(in_));
    sky += vec3(0.75, 0.8, 1.0) * star * (0.55 + 0.45 * sin(iTime * (1.0 + 3.0 * seed) + seed * 40.0));
    vec3 color = 1.0 - exp(-light * 1.8);
    color += sky * (1.0 - color);
    fragColor = vec4(color * min(1.0, 0.3 + level), 1.0);
}
