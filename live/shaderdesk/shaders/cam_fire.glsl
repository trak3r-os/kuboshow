// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Fire
// Mando: 1 = Flame height
// Mando: 2 = Turbulence
// Mando: 3 = Person light
// Mando: 4 = Fire from movement
// The person burns: flames rise from the edge of the silhouette and from whatever moves.
// The Hue control changes the colour of the fire.
//! comun
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
               mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera
//! iChannel2 = camera:flow
// r = heat, simulated in the lower left quarter of the buffer.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / (iResolution.xy * 0.5);
    if (uv.x > 1.0 || uv.y > 1.0) { fragColor = vec4(0.0); return; }
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float dt = min(iTimeDelta, 0.05);
    vec2 flow = clamp(cameraFlow(uv), -2.0, 2.0);
    float speed_ = length(flow);

    float wob = (0.1 + 0.9 * mando2) * (noise(vec2(p.x * 9.0, p.y * 6.0 - iTime * 2.6)) - 0.5) * 0.55;
    vec2 v = vec2(wob / aspect + flow.x * 0.25, (0.25 + 0.55 * mando1) * (1.0 + 0.3 * iBand1));
    float heat = texture(iChannel0, clamp(uv - v * dt, 0.0, 0.997) * 0.5).r;
    heat = max(heat * pow(mix(0.004, 0.11, mando1), dt) - 0.12 * dt, 0.0);

    float a = camera(uv).a;
    float below = max(camera(uv - vec2(0.0, 0.018)).a, camera(uv - vec2(0.0, 0.038)).a * 0.9);
    float left = camera(uv - vec2(0.012, 0.0)).a, right = camera(uv + vec2(0.012, 0.0)).a;
    float edge = (max(below - a, 0.0) + 0.45 * abs(right - left)) * iCamera.y;
    float moving = cameraMotion(uv) * smoothstep(0.03, mix(0.35, 0.7, iCamera.y), speed_)
                 * (1.0 - 0.8 * smoothstep(0.4, 0.8, iCamera.z));    // not when all the picture moves

    float flick = noise(vec2(p.x * 17.0, p.y * 17.0 - iTime * 5.0));
    float src = edge * (0.75 + 1.5 * moving) + moving * (mando4 * mix(2.6, 0.7, iCamera.y) + 0.5 * (1.0 - iCamera.y));
    heat += src * smoothstep(0.1, 0.9, flick) * dt * 11.0 * (1.0 + 0.5 * iBand1 + 0.8 * iOnset1);
    fragColor = vec4(min(heat, 1.5) * iCamera.x, 0.0, 0.0, 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A
//! iChannel1 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
vec3 fireColor(float h) {
    vec3 c = mix(vec3(0.0), vec3(0.45, 0.02, 0.0), smoothstep(0.03, 0.28, h));
    c = mix(c, vec3(1.0, 0.27, 0.01), smoothstep(0.22, 0.55, h));
    c = mix(c, vec3(1.0, 0.74, 0.08), smoothstep(0.50, 0.90, h));
    c = mix(c, vec3(1.0, 0.96, 0.75), smoothstep(0.92, 1.35, h));
    return c;
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float n1 = noise(vec2(p.x * 16.0, p.y * 9.0 - iTime * 4.0));
    float n2 = 0.5 + 0.25 * (sin(p.x * 71.0 + 5.0 * n1 + sin(p.y * 23.0 - iTime * 9.0)) + sin(p.y * 47.0 - iTime * 13.0 + p.x * 19.0));
    vec2 bend = vec2(n1 - 0.5, n2 - 0.5) * (0.008 + 0.035 * mando2);
    float heat = texture(iChannel0, clamp(uv + bend, 0.0, 0.997) * 0.5).r;
    heat = max(heat * (0.3 + 1.0 * n1 + 0.55 * n2) - 0.04, 0.0);
    vec3 fire = hueShift(fireColor(heat));

    vec4 c = camera(uv);
    float y = dot(c.rgb, vec3(0.299, 0.587, 0.114));
    vec3 warm = hueShift(vec3(1.0, 0.55, 0.3));
    vec3 body = mix(y * warm, c.rgb, 0.45) * (0.1 + 1.1 * mando3) * (0.8 + 0.2 * n1);
    vec3 color;
    if (iCamera.y > 0.5) color = mix(fire, body + fire * 0.3, c.a);
    else color = body * 0.45 * (1.0 - min(heat, 1.0)) + fire;
    fragColor = vec4(color * (0.35 + level), 1.0);
}
