// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Sparks
// Mando: 1 = Amount of sparks
// Mando: 2 = Gravity
// Mando: 3 = Spark size
// Mando: 4 = Colour mix
// Every quick movement of the hands throws a cloud of glitter that flies, falls and twinkles.
//! comun
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera:flow
// r = how much glitter is here, gb = its velocity. Simulated in the lower left quarter.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / (iResolution.xy * 0.5);
    if (uv.x > 1.0 || uv.y > 1.0) { fragColor = vec4(0.0); return; }
    float dt = min(iTimeDelta, 0.05);
    vec2 v = texture(iChannel0, uv * 0.5).gb;
    vec2 jitter = vec2(hash(floor(uv * 30.0) + floor(iTime * 6.0)), hash(floor(uv * 30.0) + 7.3 + floor(iTime * 6.0))) - 0.5;
    vec2 from = uv - (v + jitter * 0.35) * dt;
    vec4 s = texture(iChannel0, clamp(from, 0.0, 0.997) * 0.5);
    float inside = step(0.0, from.x) * step(from.x, 1.0) * step(0.0, from.y) * step(from.y, 1.0);
    float e = max(s.r * pow(0.5, dt) - 0.04 * dt, 0.0) * inside;
    v = s.gb * pow(0.45, dt) - vec2(0.0, (0.15 + 1.1 * mando2) * dt);

    vec2 flow = clamp(cameraFlow(uv), -1.5, 1.5);
    float quick = smoothstep(0.23 - 0.22 * mando1, 0.66 - 0.5 * mando1, length(flow));
    vec2 near = vec2(hash(uv * 91.0 + fract(iTime)), hash(uv * 57.0 - fract(iTime))) - 0.5;
    float born = cameraMotion(uv + near * 0.07) * quick
               * (1.0 - 0.8 * smoothstep(0.4, 0.8, iCamera.z));     // not when all the picture moves
    if (born > e) {
        e = born;
        v = flow * 1.2 + vec2(0.0, 0.28) + jitter * 0.9;
    }
    fragColor = vec4(min(e, 1.0) * iCamera.x, clamp(v, -2.0, 2.0), 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A
//! iChannel1 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
// One sheet of glitter that drifts down; each grain shines if there is glitter in the field where it is.
vec3 layer(vec2 p, float aspect, float cells, float fall, float seed) {
    vec2 drift = vec2(sin(iTime * 0.7 + seed) * 0.03, iTime * fall);
    vec2 q = (p + drift) * cells;
    q.x += hash(vec2(floor(q.y), seed)) * 0.7;
    vec2 cell = floor(q);
    float h = hash(cell + seed), h2 = hash(cell + seed + 17.7);
    vec2 d = fract(q) - 0.5 - (vec2(h, fract(h * 13.7)) - 0.5) * 0.35;
    vec2 centre = p - d / cells;
    vec2 at = vec2(centre.x / aspect, centre.y);
    vec4 s = texture(iChannel0, clamp(at, 0.0, 0.997) * 0.5);
    float alive = smoothstep(0.0, 0.12, s.r - 0.03 - 0.42 * h2);
    if (alive <= 0.0) return vec3(0.0);
    vec2 way = s.gb / max(length(s.gb), 1e-3);
    float stretch = 1.0 + min(length(s.gb), 1.5) * 1.1;
    vec2 r = vec2(dot(d, way) / stretch, dot(d, vec2(-way.y, way.x)) * sqrt(stretch));
    float size = (0.12 + 0.26 * mando3) * (0.6 + 0.8 * h) * (0.4 + 0.6 * min(s.r * 2.0, 1.0));
    float core = smoothstep(size, size * 0.35, length(r));
    float glint = max(0.0, 1.0 - abs(d.x) * 28.0) * max(0.0, 1.0 - abs(d.y) * 2.2)
                + max(0.0, 1.0 - abs(d.y) * 28.0) * max(0.0, 1.0 - abs(d.x) * 2.2);
    float twinkle = 0.65 + 0.35 * sin(iTime * (7.0 + 6.0 * h) + h2 * 40.0);
    vec3 gold = mix(vec3(1.0, 0.62, 0.12), vec3(1.0, 0.92, 0.6), h);
    vec3 party = 0.55 + 0.45 * cos(6.2831853 * (h2 * 1.7 + vec3(0.0, 0.33, 0.67)));
    vec3 tone = mix(gold, party, step(1.0 - mando4 * 0.9, fract(h * 7.31)));
    float star = step(0.72, fract(h2 * 5.7)) * glint * twinkle;
    return tone * (core * (0.55 + 0.65 * twinkle) + star * 0.9) * alive + vec3(core * core * 0.25 * twinkle * alive);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float cloud = texture(iChannel0, uv * 0.5).r;
    vec3 glitter = vec3(0.0);
    if (cloud > 0.012)
        glitter = layer(p, aspect, 16.0, 0.07, 1.0) + layer(p, aspect, 24.0, 0.13, 5.0) + layer(p, aspect, 36.0, 0.04, 9.0);
    glitter *= 1.15 + 0.5 * iOnset1;
    glitter += vec3(1.0, 0.55, 0.12) * cloud * cloud * 0.3;
    vec4 c = camera(uv);
    vec3 person = c.rgb * c.a * mix(0.3, 0.6, iCamera.y);
    vec3 color = person + hueShift(glitter);
    fragColor = vec4(color * (0.35 + level), 1.0);
}
