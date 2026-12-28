// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Kaleidoscope
// Mando: 1 = Sides
// Mando: 2 = Turning speed
// Mando: 3 = Zoom
// Mando: 4 = Ring colours
// The dancer multiplied into a turning flower of 4 to 12 mirrored sides.
//! iChannel0 = camera
//! iChannel1 = camera:flow
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float aspect = iResolution.x / iResolution.y;
    vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    float r = length(p);
    float sides = floor(4.0 + 8.0 * mando1 + 0.5);
    float seg = 6.2831853 / sides;
    float a = atan(p.y, p.x + 1e-6) + iTime * (mando2 - 0.2) * 0.35;
    a = abs(mod(a, seg) - 0.5 * seg);
    vec2 q = r * vec2(cos(a), sin(a));              // q.x goes out from the centre, q.y across the mirror

    // The person stands along the radius, feet in the middle and head outwards.
    float zoom = mix(2.3, 1.3, mando3) * (1.0 - 0.06 * iOnset1);
    vec2 at = vec2(0.5 + 0.07 * sin(iTime * 0.23) + (q.y * zoom - 0.07) / max(iCamera.w, 0.5), q.x * zoom * 0.98 + 0.02);
    if (iCamera.y < 0.5) at = 1.0 - abs(1.0 - mod(at, 2.0));
    vec4 c = camera(at);
    float glow = cameraSoft(at);

    vec3 ring = hueShift(0.55 + 0.45 * cos(6.2831853 * (r * 1.3 - iTime * 0.08 + vec3(0.0, 0.33, 0.67))));
    float y = dot(c.rgb, vec3(0.299, 0.587, 0.114));
    vec3 body = mix(hueShift(c.rgb), ring * (0.15 + 1.25 * y), mando4) * c.a;
    vec3 color = body;
    if (iCamera.y > 0.5) {
        // Behind the ring, smaller dancers in the gaps between the petals.
        vec2 q2 = r * vec2(cos(0.5 * seg - a), sin(0.5 * seg - a));
        vec4 small = camera(vec2(0.5 + (q2.y * zoom * 2.1 - 0.05) / max(iCamera.w, 0.5), q2.x * zoom * 2.1 + 0.02));
        float ys = dot(small.rgb, vec3(0.299, 0.587, 0.114));
        color += ring.brg * (0.1 + 0.9 * ys) * small.a * (1.0 - c.a) * 0.75;
        color += ring * glow * (1.0 - c.a) * (0.65 + 0.5 * iBand1);
    }
    fragColor = vec4(color * iCamera.x * (0.35 + level), 1.0);
}
