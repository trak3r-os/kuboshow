// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Aura
// Mando: 1 = Reach
// Mando: 2 = Ring spacing
// Mando: 3 = Ring speed
// Mando: 4 = Ring width
// Rings of coloured light grow out of the silhouette, faster and brighter with the bass, with the
// person on top. Without a cut-out the rings come out of whatever moves.
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = camera
//! iChannel2 = camera:flow
// r = closeness to the silhouette (1 - distance in picture heights), spreading a step each frame;
// g = how far the rings have travelled, in eighths; b = the body, smoothed.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    float dt = clamp(iTimeDelta, 0.0, 0.05);
    vec4 last = texture(iChannel0, uv);
    float mask;
    if (iCamera.y > 0.5) mask = camera(uv).a;
    else {
        // Without a cut-out, what moves: a rounder and steadier shape than the raw movement.
        vec2 e = vec2(0.045 / aspect, 0.045);
        float side = (iFrame & 1) == 0 ? 1.0 : -1.0;
        float soft = 0.5 * (cameraSoft(uv + vec2(e.x, side * e.y)) + cameraSoft(uv - vec2(e.x, side * e.y)));
        soft = mix(iFrame == 0 ? 0.0 : last.b, soft, 0.12);
        mask = soft;
    }
    float body = iCamera.y > 0.5 ? mask : step(0.045, mask) * iCamera.x;
    float closeness = 0.0;
    if (body > 0.5) closeness = 1.0;
    else {
        float turn = float(iFrame % 8) * 0.131;
        float reach = 0.55 * max(dt, 0.02);                 // picture heights per frame
        for (int i = 0; i < 6; i++) {
            float a = turn + float(i) * 1.047198;
            vec2 way = vec2(cos(a) / aspect, sin(a)) * reach;
            closeness = max(closeness, texture(iChannel0, uv + way).r - reach);
        }
    }
    float travel = iFrame == 0 ? 0.0 : last.g;
    travel = fract(travel + dt * (0.25 + 2.2 * mando3) * (1.0 + 1.6 * iBand1 + 0.8 * iOnset1) / 8.0);
    fragColor = vec4(closeness, travel, mask, 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec4 field = texture(iChannel0, uv);
    float d = 1.0 - field.r;
    float k = d / (0.055 + 0.07 * mando2) - field.g * 8.0;
    float f = fract(k), id = mod(floor(k), 8.0);
    float width = 0.34 + 0.42 * mando4;
    float ring = smoothstep(0.0, 0.07, f) * smoothstep(width + 0.07, width - 0.03, f);
    vec3 paint = 0.5 + 0.5 * cos(6.2831853 * (id * 0.375 + vec3(0.0, 0.33, 0.67)));
    paint = smoothstep(0.05, 0.95, paint);
    float far_ = 0.24 + 0.50 * mando1 + 0.10 * iBand2;
    float fade = smoothstep(far_, far_ * 0.35, d);
    vec3 color = paint * ring * fade * (0.9 + 0.5 * iBand1);
    // A hot line that hugs the body.
    color += vec3(1.0, 0.92, 0.75) * smoothstep(0.028, 0.006, d) * (0.95 + 0.5 * iOnset1) * step(0.5, iCamera.y);
    color = hueShift(color) * smoothstep(0.0, 0.1, field.r) * iCamera.x;

    vec4 c = camera(uv);
    if (iCamera.y > 0.5) color = mix(color, c.rgb, c.a);
    else {
        // The moving part of the picture stays clean; the rings are around it.
        float soft = max(smoothstep(0.02, 0.05, field.b), smoothstep(0.06, 0.025, d) * smoothstep(0.0, 0.1, field.r));
        color = color * (1.0 - soft) + c.rgb * (0.14 + 0.86 * soft);
    }
    fragColor = vec4(color, 1.0);
}
