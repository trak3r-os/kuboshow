// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Slit Scan
// Mando: 1 = Time spread
// Mando: 2 = Direction
// Mando: 3 = Time colours
// Mando: 4 = Person light
// Every row of the picture shows a different moment: spin or wave and the body twists like rubber.
// Direction, from low to high: columns, rings, head now and feet late (middle), feet now and head late.
//! iChannel0 = camera
//! iChannel1 = camera:past
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    float late;                                     // 0 = now .. 1 = the oldest
    if (mando2 < 0.2) late = uv.x;
    else if (mando2 < 0.4) late = length((uv - vec2(0.5, 0.55)) * vec2(aspect, 1.0)) * 1.4;
    else if (mando2 < 0.75) late = (0.92 - uv.y) * 1.15;
    else late = (uv.y - 0.08) * 1.15;
    float age = clamp(late, 0.0, 1.0) * mando1 * 1.3 * (1.0 + 0.15 * iOnset1);
    age = min(floor(age * 30.0 + 0.5) / 30.0, 1.0);      // one stored picture per band: no double images

    vec4 c = cameraPast(uv, age);
    if (age < 0.01) c = camera(uv);
    float a = smoothstep(0.3, 0.7, c.a);
    float t = clamp(late, 0.0, 1.0);
    vec3 moment = hueShift(0.55 + 0.45 * cos(6.2831853 * (t * 0.75 + vec3(0.0, 0.33, 0.67))));
    float y = dot(c.rgb, vec3(0.299, 0.587, 0.114));
    vec3 color = mix(c.rgb, moment * (0.2 + 1.1 * y), mando3 * 0.7 * smoothstep(0.0, 0.5, t));
    color *= 0.4 + 1.2 * mando4;
    color *= iCamera.y > 0.5 ? a : 1.0;
    fragColor = vec4(color * iCamera.x * (0.35 + level), 1.0);
}
