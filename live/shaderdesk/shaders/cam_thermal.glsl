// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Thermal
// Mando: 1 = Sensitivity
// Mando: 2 = Movement heat
// Mando: 3 = Heat trail
// Mando: 4 = Scale and reading
// You seen by a heat camera: violet, orange and white. Skin glows, whatever moves gets hotter and
// leaves a cooling ghost of itself behind; a temperature scale stands at the side.
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = camera
//! iChannel2 = camera:flow
// r = heat, remembered so that it cools slowly. A thermal camera is soft: five readings, blurred.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 d = cameraTexel() * 2.5;
    vec4 c = camera(uv) * 2.0;
    c += camera(uv + d) + camera(uv - d) + camera(uv + vec2(d.x, -d.y)) + camera(uv + vec2(-d.x, d.y));
    c /= 6.0;
    float y = dot(c.rgb, vec3(0.299, 0.587, 0.114));
    // Warm colours like those of a face or a hand count as body heat.
    float skin = smoothstep(0.08, 0.28, c.r - c.b) * smoothstep(0.02, 0.10, c.g - c.b) * smoothstep(0.3, 0.55, c.r);
    float moving = cameraMotion(uv);
    bool cut = iCamera.y > 0.5;
    float target;
    if (cut) target = c.a * (0.24 + 0.42 * y + 0.24 * skin + 0.40 * mando2 * moving);
    else target = 0.04 + 0.55 * y * y + 0.22 * skin + 0.65 * mando2 * moving;
    target *= step(0.01, iCamera.x);

    // What was hot stays a while, and the heat drifts upwards.
    float old = texture(iChannel0, uv - vec2(0.0, 0.0022)).r;
    float dt = clamp(iTimeDelta, 0.0, 0.1);
    float keep = exp(-dt * mix(9.0, 0.5, sqrt(mando3)));
    float heat = target > old ? mix(old, target, 1.0 - exp(-dt * 30.0)) : max(target, old * keep - 0.02 * dt);
    fragColor = vec4(clamp(heat, 0.0, 1.3), 0.0, 0.0, 1.0);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float hash(vec2 p) {                                        // of the bits: it stays good after hours of show
    uvec2 q = floatBitsToUint(p);
    uint n = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    n = (n ^ (n >> 16)) * 2246822519u;
    n = (n ^ (n >> 13)) * 3266489917u;
    return float(n >> 8) / 16777216.0;
}
vec3 palette(float t) {
    vec3 c = mix(vec3(0.0), vec3(0.14, 0.0, 0.40), smoothstep(0.03, 0.22, t));
    c = mix(c, vec3(0.62, 0.0, 0.60), smoothstep(0.20, 0.42, t));
    c = mix(c, vec3(0.95, 0.12, 0.12), smoothstep(0.40, 0.55, t));
    c = mix(c, vec3(1.0, 0.52, 0.0), smoothstep(0.53, 0.68, t));
    c = mix(c, vec3(1.0, 0.92, 0.15), smoothstep(0.68, 0.84, t));
    return mix(c, vec3(1.0), smoothstep(0.86, 1.02, t));
}
const int FONT[11] = int[11](31599, 11415, 29671, 29391, 23497, 31183, 31215, 29266, 31727, 31695, 14627);  // 0-9, C
float glyph(vec2 p, int n) {
    if (p.x < 0.0 || p.x >= 3.0 || p.y < 0.0 || p.y >= 5.0) return 0.0;
    ivec2 q = ivec2(p);
    return float((FONT[n] >> (q.y * 3 + 2 - q.x)) & 1);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float scale = iResolution.y / 600.0;
    float gain = mix(0.75, 1.25, mando1);
    float t = texture(iChannel0, uv).r * gain * (1.0 + 0.08 * iBand1);
    float grain = hash(floor(fragCoord / (3.0 * scale)) + floor(iTime * 15.0) * vec2(17.0, 29.0)) - 0.5;
    vec3 color = palette(t + grain * 0.045 * smoothstep(0.02, 0.2, t));

    if (mando4 > 0.04) {
        float d = max(2.0, floor((2.0 + 7.0 * mando4) * scale));
        vec2 size = iResolution.xy;
        // The scale at the right, with its two ends.
        vec2 lo = vec2(size.x - 8.0 * d, 9.0 * d), hi = vec2(size.x - 5.0 * d, size.y - 9.0 * d);
        if (fragCoord.x > lo.x && fragCoord.x < hi.x && fragCoord.y > lo.y && fragCoord.y < hi.y)
            color = palette((fragCoord.y - lo.y) / (hi.y - lo.y));
        float ink = 0.0;
        if (fragCoord.x > size.x - 14.0 * d && (fragCoord.y < 8.0 * d || fragCoord.y > size.y - 8.0 * d)) {
            vec2 p = floor((fragCoord - vec2(size.x - 10.0 * d, size.y - 7.0 * d)) / d);
            ink += glyph(p, 4) + glyph(p - vec2(4.0, 0.0), 0);
            p = floor((fragCoord - vec2(size.x - 10.0 * d, 2.0 * d)) / d);
            ink += glyph(p, 1) + glyph(p - vec2(4.0, 0.0), 8);
        }
        // A sight in the middle and what it reads there.
        vec2 r = abs(fragCoord - size * 0.5);
        ink += step(min(r.x, r.y), 1.2 * scale) * step(1.5 * d, max(r.x, r.y)) * step(max(r.x, r.y), 3.5 * d);
        vec2 p = floor((fragCoord - size * 0.5 - vec2(2.5 * d, 2.0 * d)) / d);
        if (p.x >= 0.0 && p.x < 18.0 && p.y >= 0.0 && p.y < 5.0) {
            float heat = clamp(texture(iChannel0, vec2(0.5)).r * gain, 0.0, 1.0);
            int tenths = int(180.0 + 220.0 * heat);
            ink += glyph(p, tenths / 100) + glyph(p - vec2(4.0, 0.0), (tenths / 10) % 10)
                 + glyph(p - vec2(10.0, 0.0), tenths % 10) + glyph(p - vec2(14.0, 0.0), 10);
            ink += float(p.x == 8.0 && p.y == 0.0);
        }
        color = mix(color, vec3(0.92), min(ink, 1.0));
    }
    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
