// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Echo
// Mando: 1 = Time between poses
// Mando: 2 = How long they stay
// Mando: 3 = Sideways step
// Mando: 4 = Pose filling
// Behind the person stay their last poses, drawn in the colours of the rainbow, like a chronophotograph.
// Without a cut-out the outlines are those of whatever moves.
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera
//! iChannel2 = camera:flow
// rgb = the old poses. The pixel in the corner counts the poses taken.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float dt = min(iTimeDelta, 0.05);
    float every = 0.12 * pow(9.0, mando1);
    float tick = mod(floor(iTime / every), 1000.0);
    vec4 state = texelFetch(iChannel0, ivec2(0), 0);
    bool take = state.r != tick || iFrame == 0;
    float pose = take ? mod(state.g + 1.0, 70.0) : state.g;
    if (ivec2(fragCoord) == ivec2(0)) { fragColor = vec4(tick, pose, 0.0, 1.0); return; }

    vec2 from = take ? uv - vec2((mando3 - 0.5) * 0.16, 0.0) : uv;
    float fade = pow(0.02, dt / (1.0 * pow(12.0, mando2)));
    vec3 old = max(texture(iChannel0, from).rgb * fade - 0.02 * dt, 0.0);
    old *= step(0.0, from.x) * step(from.x, 1.0) * step(2.5, max(fragCoord.x, fragCoord.y));
    if (take) {
        vec2 t = vec2(3.5) / iResolution.xy;
        vec4 c = camera(uv);
        vec4 e = camera(uv + vec2(t.x, 0.0)), w = camera(uv - vec2(t.x, 0.0));
        vec4 n = camera(uv + vec2(0.0, t.y)), s = camera(uv - vec2(0.0, t.y));
        float y = dot(c.rgb, vec3(0.299, 0.587, 0.114));
        float body, line;
        if (iCamera.y > 0.5) {
            body = c.a;
            line = max(max(abs(e.a - c.a), abs(w.a - c.a)), max(abs(n.a - c.a), abs(s.a - c.a)));
        } else {
            // The pose of what moves: its picture, and its edges drawn in full colour.
            float moves = smoothstep(0.2, 0.75, cameraMotion(uv));
            float change = length(e.rgb - w.rgb) + length(n.rgb - s.rgb);
            line = smoothstep(0.08, 0.3, change) * moves;
            body = moves;
        }
        vec3 colour = 0.55 + 0.45 * cos(6.2831853 * (pose * 0.1 + hue - 0.5 + vec3(0.0, 0.33, 0.67)));
        vec3 inside = colour * (0.06 + mando4 * mix(1.4, 0.55, iCamera.y) * (0.25 + y));
        old = mix(old, inside, body * 0.93);
        old = mix(old, colour * 1.1, smoothstep(0.15, 0.7, line));
    }
    fragColor = vec4(old * iCamera.x, 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A
//! iChannel1 = camera
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 trail = texture(iChannel0, uv).rgb * step(2.5, max(fragCoord.x, fragCoord.y));
    trail *= 1.0 + 0.35 * iOnset1;
    vec4 c = camera(uv);
    vec3 color;
    if (iCamera.y > 0.5) color = mix(trail, c.rgb, c.a);
    else color = c.rgb * 0.25 * (1.0 - min(1.0, max(trail.r, max(trail.g, trail.b)) * 1.6)) + trail * 1.3;
    fragColor = vec4(color * (0.35 + level), 1.0);
}
