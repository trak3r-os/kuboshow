// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera RGB Delay
// Mando: 1 = Delay
// Mando: 2 = Ghost strength
// Mando: 3 = Which colour leads
// Mando: 4 = Still picture light
// Red, green and blue live in different moments: whoever moves leaves coloured ghosts, whoever stays still is normal.
//! iChannel0 = camera
//! iChannel1 = camera:past
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
float top(vec3 c) { return max(c.r, max(c.g, c.b)); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    // Whole stored pictures (thirtieths of the past), so that each ghost is one clean image.
    float step_ = max(1.0, floor(mix(1.0, 11.0, mando1) * (1.0 + 0.4 * iBand1) + 0.5)) / 30.0;
    vec4 now = camera(uv);
    vec4 old = cameraPast(uv, step_);
    vec4 older = cameraPast(uv, step_ * 2.0);
    now.rgb *= now.a;
    old.a = smoothstep(0.25, 0.75, old.a);
    older.a = smoothstep(0.25, 0.75, older.a);
    old.rgb *= old.a;
    older.rgb *= older.a;

    // A ghost is where a moment differs from the present: there it shines in its pure colour.
    float ghost1 = smoothstep(0.14, 0.42, length(old.rgb - now.rgb)) * mando2;
    float ghost2 = smoothstep(0.14, 0.42, length(older.rgb - now.rgb)) * mando2;
    float boost = 0.4 + 1.2 * mando2;
    int lead = int(clamp(mando3 * 3.0, 0.0, 2.99));      // 1 (the middle) = red is the present
    int red = (lead + 2) % 3, green = (red + 1) % 3, blue = (red + 2) % 3;
    vec3 color;
    color[red] = mix(now[red], max(now[red], top(now.rgb) * boost), max(ghost1, ghost2) * step(top(old.rgb), top(now.rgb)));
    color[green] = mix(old[green], top(old.rgb) * boost, ghost1);
    color[blue] = mix(older[blue], top(older.rgb) * boost, ghost2);
    float still = 1.0 - max(ghost1, ghost2);
    if (iCamera.y < 0.5) color *= mix(1.0, 0.1 + 1.4 * mando4, still);
    else color *= mix(1.0, 0.3 + 1.4 * mando4, still);
    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
