// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Snow
// Mando: 1 = Snow depth
// Mando: 2 = Snowfall
// Mando: 3 = Person light
// Mando: 4 = Wind
// Snow falls and settles on the head, shoulders and arms of the person, and slides off when they move.
// Without a cut-out it settles on the top edges of the things in the picture.
//! comun
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float grain(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
               mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera
//! iChannel2 = camera:flow
// r = snow that lies, g = snow that has come loose and falls. Simulated in the lower left quarter.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 half_ = iResolution.xy * 0.5;
    vec2 uv = fragCoord / half_;
    if (uv.x > 1.0 || uv.y > 1.0) { fragColor = vec4(0.0); return; }
    float dt = min(iTimeDelta, 0.05);
    float texel = 1.0 / half_.y;
    vec2 old = texture(iChannel0, uv * 0.5).rg;
    float lumpy = grain(vec2(uv.x * 46.0, 3.7));
    float deep = mix(0.025, 0.085, mando1) * (0.65 + 0.7 * lumpy);
    // Snow rides on whatever carries it slowly; a quick movement throws it off.
    vec2 flow = cameraFlow(uv - vec2(0.0, deep * 0.7));
    float shaken = smoothstep(0.4, 1.0, length(flow));
    vec2 ride = clamp(uv - clamp(flow, -0.5, 0.5) * dt, 0.0, 0.997);
    float lies = max(old.r, texture(iChannel0, ride * 0.5).r);
    float under = texture(iChannel0, clamp(uv - vec2(0.0, texel * 1.5), 0.0, 0.997) * 0.5).r;
    float next = 0.0, loose = 0.0, ground = 0.0, hidden = 0.0;
    if (iCamera.y > 0.5) {
        float here = camera(uv).a;
        float a0 = camera(uv - vec2(0.0, texel * 2.5)).a;
        float a1 = camera(uv - vec2(0.0, deep * 0.5)).a, a2 = camera(uv - vec2(0.0, deep)).a;
        if (here > 0.5) hidden = max(old.r, under) * pow(0.1, dt);     // covered: it is pushed up with the body
        else {
            ground = step(0.5, max(max(a0, a1), a2));
            ground *= step(0.5, max(a0, smoothstep(0.1, 0.5, under)));    // only on top of the body or of snow
            if (ground > 0.0 && a0 > 0.5) lies = max(lies, under * 0.97);
        }
    } else {
        vec3 mine = camera(uv).rgb, below = camera(uv - vec2(0.0, deep * 0.5)).rgb;
        ground = smoothstep(0.1, 0.28, abs(dot(mine - below, vec3(0.299, 0.587, 0.114))));
        shaken = smoothstep(0.1, 0.6, cameraMotion(uv));
        ground *= 1.0 - shaken;                                       // what moves does not hold snow
        lies = old.r;
    }
    if (ground > 0.0) {
        float feed = (0.25 + 1.5 * mando2) * (0.5 + grain(uv * 60.0 + floor(iTime * 5.0) * 7.13));
        next = min(lies + dt * feed * 2.2 * ground, 1.0);
        loose = next * min(1.0, shaken * dt * 9.0);
        next -= loose;
    } else if (hidden > 0.0) {
        next = hidden;
    } else {
        loose = old.r;                                  // nothing holds it any more
    }
    vec2 from = uv + vec2((0.5 - mando4) * 0.12 + 0.03 * sin(uv.y * 25.0 + iTime * 3.0), 0.34) * dt;
    float falling = texture(iChannel0, clamp(from, 0.0, 0.997) * 0.5).g * step(from.y, 0.997);
    falling = max(falling * pow(0.25, dt) - 0.08 * dt, loose);
    fragColor = vec4(next * iCamera.x, falling * iCamera.x, 0.0, 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A
//! iChannel1 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
float flakes(vec2 p, float cells, float fall, float seed, float size) {
    float wind = (mando4 - 0.5) * 0.35;
    vec2 q = p * cells + vec2(-wind * iTime * cells + sin(iTime * 0.8 + p.y * 7.0 + seed) * 0.35, iTime * fall * cells);
    q.y += hash(vec2(floor(q.x), seed)) * 9.0;
    vec2 cell = floor(q);
    float h = hash(cell + seed);
    vec2 d = fract(q) - 0.5 - (vec2(h, fract(h * 17.3)) - 0.5) * 0.55;
    return smoothstep(size, size * 0.35, length(d)) * step(fract(h * 7.7), 0.12 + 0.55 * mando2);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    vec4 c = camera(uv);
    float person = c.a * iCamera.y;
    vec2 s = texture(iChannel0, uv * 0.5).rg;
    float over = texture(iChannel0, clamp(uv + vec2(0.0, 0.012), 0.0, 0.997) * 0.5).r;

    vec3 cold = hueShift(vec3(0.55, 0.72, 1.0));
    vec3 color = c.rgb * c.a * mix(vec3(0.8), cold, 0.35) * (0.2 + 0.8 * mando3) * mix(0.55, 1.0, iCamera.y);

    float far = flakes(p, 19.0, 0.11, 3.0, 0.16) * 0.45 + flakes(p, 12.0, 0.17, 11.0, 0.17) * 0.75;
    color += mix(cold, vec3(1.0), 0.5) * far * (1.0 - person);

    if (s.r > 0.02) {
        float fine = grain(p * 120.0);
        float white = smoothstep(0.15, 0.5, s.r + (fine - 0.5) * 0.25) * (1.0 - person);
        vec3 snow = mix(cold * 0.75, vec3(1.0), smoothstep(0.2, 0.85, over * 0.5 + s.r * 0.5)) * (0.88 + 0.2 * fine);
        color = mix(color, snow, white);
    }
    if (s.g > 0.02) {
        float crumbs = smoothstep(0.45, 0.8, grain(vec2(p.x * 80.0, (p.y + iTime * 0.34) * 80.0)) + s.g * 0.35);
        color = mix(color, vec3(0.93, 0.96, 1.0), crumbs * smoothstep(0.02, 0.35, s.g));
    }
    color += vec3(flakes(p, 7.5, 0.24, 23.0, 0.13)) * 0.9;
    fragColor = vec4(color * iCamera.x * (0.35 + level), 1.0);
}
