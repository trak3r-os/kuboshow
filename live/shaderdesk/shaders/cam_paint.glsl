// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Paint
// Mando: 1 = How long paint stays
// Mando: 2 = Brush strength
// Mando: 3 = Colour speed
// Mando: 4 = Person light
// The person paints with their body: whatever moves leaves wet, glossy colour that flows and slowly dries.
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera:flow
// rgb = paint (black is none), a = how wet it is. Painted in the lower left quarter.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / (iResolution.xy * 0.5);
    if (uv.x > 1.0 || uv.y > 1.0) { fragColor = vec4(0.0); return; }
    float dt = min(iTimeDelta, 0.05);
    float wet = texture(iChannel0, uv * 0.5).a;
    vec2 flow = clamp(cameraFlow(uv), -1.5, 1.5);
    // Wet paint is dragged by what moves and runs down a little, in drips of different speeds.
    float drip = 0.015 + 0.09 * pow(0.5 + 0.5 * sin(uv.x * 90.0 + sin(uv.x * 37.0) * 3.0), 6.0);
    vec2 from = uv - (flow * 0.8 - vec2(0.0, drip)) * dt * min(wet * 2.0, 1.0);
    vec4 old = texture(iChannel0, clamp(from, 0.0, 0.997) * 0.5);
    float keep = pow(mix(0.62, 0.99, mando1), dt);
    vec3 paint = max(old.rgb * keep - 0.012 * dt, 0.0) * step(from.y, 1.0);
    wet = max(max(old.a, wet * 0.9) - dt * 0.35, 0.0);

    float speed_ = length(flow);
    // Around the body too (the blurred cut-out), so that the stroke shows beside whoever makes it.
    float brush = cameraMotion(uv) * smoothstep(0.06, 0.45, speed_) * smoothstep(0.02, 0.2, cameraSoft(uv))
                * (1.0 - 0.8 * smoothstep(0.4, 0.8, iCamera.z));    // not when all the picture moves
    if (brush > 0.02) {
        float turn = iTime * (0.02 + 0.22 * mando3) + atan(flow.y, flow.x + 1e-5) * 0.08 + uv.y * 0.3 + uv.x * 0.2;
        vec3 colour = 0.5 + 0.5 * cos(6.2831853 * (turn + vec3(0.0, 0.33, 0.67)));
        colour = clamp(colour * colour * 1.6, 0.0, 1.15);
        float load = min(brush * dt * (3.0 + 16.0 * mando2) * (1.0 + iOnset1), 1.0);
        paint = mix(paint, colour, load);
        wet = max(wet, brush);
    }
    fragColor = vec4(paint * iCamera.x, wet * iCamera.x);
}
//! pasada Image
//! iChannel0 = buffer:A
//! iChannel1 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
float thick(vec3 p) { return max(p.r, max(p.g, p.b)); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 at = uv * 0.5;
    vec4 p = texture(iChannel0, at);
    vec2 t = 3.0 / iResolution.xy;
    float here = thick(p.rgb);
    vec2 slope = vec2(thick(texture(iChannel0, at + vec2(t.x, 0.0)).rgb), thick(texture(iChannel0, at + vec2(0.0, t.y)).rgb)) - here;
    // Light from above left on the relief of the paint; a sharp highlight while it is wet.
    float relief = dot(slope, vec2(1.0, -1.0));
    float gloss = pow(clamp(relief * 3.5, 0.0, 1.0), 2.0) * (0.15 + 0.85 * p.a);
    vec3 paint = hueShift(p.rgb) * (0.85 + 0.15 * p.a + clamp(relief * 1.6, -0.45, 0.4)) + vec3(gloss) * 0.75;

    vec4 c = camera(uv);
    float y = dot(c.rgb, vec3(0.299, 0.587, 0.114));
    vec3 color;
    if (iCamera.y > 0.5) {
        vec3 body = c.rgb * (0.2 + 0.8 * mando4) + paint * 0.22;
        color = mix(paint, body, c.a);
    } else {
        vec3 room = mix(vec3(y), c.rgb, 0.3) * (0.05 + 0.6 * mando4);
        color = room * (1.0 - min(here, 1.0) * 0.8) + paint;
    }
    fragColor = vec4(color * (0.35 + level), 1.0);
}
