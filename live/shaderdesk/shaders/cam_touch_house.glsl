// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Touch the House
// Mando: 1 = Reach of the light
// Mando: 2 = How long it stays
// Mando: 3 = Body
// Mando: 4 = Sparks
// The windows are dark until the body in front of the camera touches them: the frames it reaches light up like neon,
// the window fills with colour and the glow fades slowly when the arm leaves.
//! comun
vec3 paint(float n) { return 0.5 + 0.5 * cos(6.2831853 * (n + vec3(0.92, 0.28, 0.62))); }
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = camera:flow
//! iChannel2 = contours
// r = how lit the wall is here. It spreads along the frame, so a hand on a corner ends up lighting the whole window.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float dt = min(iTimeDelta, 0.05), d = contourDistance(uv);
    vec2 n = contourNormal(uv), px = 1.0 / iResolution.xy;
    vec2 along = vec2(-n.y, n.x) * px * (6.0 + 500.0 * dt);
    float near = smoothstep(0.03, 0.004, d);
    float old = texture(iChannel0, uv).r;
    float spread = max(texture(iChannel0, uv + along).r, texture(iChannel0, uv - along).r);
    spread = max(spread, texture(iChannel0, uv - n * px * 5.0).r);
    float lit = max(old, spread * near * 0.985);
    float stay = mix(0.35, 4.0, mando2);
    lit *= exp(-dt / stay);
    float body = smoothstep(0.30, 0.65, cameraSoft(uv)) * (0.15 + 0.85 * smoothstep(0.02, 0.25, cameraMotion(uv) + iCamera.y * 0.12));
    lit = max(lit, body * near);
    if (iFrame < 2 || !(lit >= 0.0)) lit = 0.0;
    fragColor = vec4(clamp(lit, 0.0, 1.0), 0.0, 0.0, 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = camera
//! iChannel2 = contours
//! iChannel3 = camera:flow
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float d = contourDistance(uv), lit = texture(iChannel0, uv).r;
    vec3 edge = contourEdge(uv);
    vec3 tint = hueShift(paint(edge.y * 2.3 + 0.04 * iTime));
    float reach = mix(60.0, 14.0, mando1);

    float line = smoothstep(0.009, 0.003, abs(d));
    float halo = exp(-abs(d) * reach);
    float run = 0.65 + 0.35 * sin(edge.x * 6.2831853 * 3.0 - iTime * 5.0);
    vec3 color = mix(tint, vec3(1.0), 0.45 * lit) * line * (0.10 + 1.5 * lit * run);
    vec2 near = uv - contourNormal(uv) * (max(d, 0.0) + 0.004) * vec2(iResolution.y / iResolution.x, 1.0);
    float glow = texture(iChannel0, near).r;                 // the light of the closest frame reaches the wall
    color += tint * halo * glow * (0.55 + 0.5 * iBand1);
    color += tint * step(d, 0.0) * lit * 0.38;

    // The body: a dim shape, so that whoever plays sees where the hands are.
    vec4 c = camera(uv);
    float shape = iCamera.y > 0.5 ? c.a : smoothstep(0.15, 0.6, cameraMotion(uv));
    float rim = iCamera.y > 0.5 ? shape * (1.0 - smoothstep(0.55, 0.95, cameraSoft(uv))) : shape * 0.6;
    vec3 body = hueShift(vec3(0.16, 0.30, 0.62)) * (shape * 0.35 + rim * 1.5) + c.rgb * shape * 0.25;
    color = mix(color, color * 0.45, shape * mando3) + body * mando3 * 1.4;

    // Sparks where the hand meets the frame.
    vec2 cell = floor(uv * vec2(160.0, 120.0));
    float s = fract(sin(dot(cell, vec2(12.9898, 78.233)) + floor(iTime * 12.0) * 1.7) * 43758.5453);
    color += vec3(1.0, 0.9, 0.7) * step(0.965, s) * smoothstep(0.03, 0.0, abs(d)) * lit * lit * mando4 * 1.6;
    fragColor = vec4(color, 1.0);
}
