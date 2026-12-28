// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Water
// Mando: 1 = Water level
// Mando: 2 = Wave strength
// Mando: 3 = Calm ripples
// Mando: 4 = Water colour
// The person stands over dark water that mirrors them; every movement starts waves in the reflection.
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera:flow
// r = height of the water, g = its height one frame before. Simulated in a corner, on the mirrored picture.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 area = iResolution.xy * 0.25;
    if (fragCoord.x > area.x || fragCoord.y > area.y) { fragColor = vec4(0.0); return; }
    vec2 uv = fragCoord / area;
    float dt = min(iTimeDelta, 0.05);
    ivec2 at = ivec2(fragCoord), top = ivec2(area) - 1;
    vec2 s = texelFetch(iChannel0, at, 0).rg;
    if (dt <= 0.0) { fragColor = vec4(s, 0.0, 1.0); return; }
    float around = texelFetch(iChannel0, clamp(at + ivec2(1, 0), ivec2(0), top), 0).r
                 + texelFetch(iChannel0, clamp(at - ivec2(1, 0), ivec2(0), top), 0).r
                 + texelFetch(iChannel0, clamp(at + ivec2(0, 1), ivec2(0), top), 0).r
                 + texelFetch(iChannel0, clamp(at - ivec2(0, 1), ivec2(0), top), 0).r;
    float frames = dt * 30.0;
    float speed2 = min(0.24 * frames * frames, 0.46);
    float next = s.r + (s.r - s.g) * pow(0.97, frames) + speed2 * (around - 4.0 * s.r);
    next *= pow(0.985, frames);
    // The water goes from side to side of the wall; the picture over it may be narrower.
    float scale = 1.0 / (1.0 - mix(0.14, 0.5, mando1));
    vec2 q = vec2((uv.x - 0.5) * mix(scale, 1.0, 1.0 - iCamera.y) + 0.5, uv.y);
    float push = cameraMotion(q) * smoothstep(0.1, 0.9, length(cameraFlow(q)))
               * (1.0 - 0.8 * smoothstep(0.4, 0.8, iCamera.z));
    next += push * sin(iTime * 15.0 + uv.x * 31.0 + uv.y * 23.0) * dt * (2.2 + 2.0 * iOnset1);
    fragColor = vec4(clamp(next, -1.0, 1.0) * iCamera.x, s.r * iCamera.x, 0.0, 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A
//! iChannel1 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
// The picture standing on the shore line: a little smaller, its sides mirrored when there is no cut-out.
vec4 standing(vec2 q) {
    if (iCamera.y < 0.5) q.x = 1.0 - abs(1.0 - mod(q.x + 2.0, 2.0));
    return camera(q);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float shore = mix(0.14, 0.5, mando1);
    float scale = 1.0 / (1.0 - shore);
    float x = (uv.x - 0.5) * mix(scale, 1.0, 1.0 - iCamera.y) + 0.5;
    vec3 color;
    if (uv.y >= shore) {
        vec4 c = standing(vec2(x, (uv.y - shore) * scale));
        color = c.rgb * c.a * mix(0.65, 1.0, iCamera.y);
    } else {
        float depth = (shore - uv.y) * scale;                       // 0 at the shore
        float reach = depth * min((1.0 - shore) / shore, 2.0) * 1.02;    // height in the picture that is mirrored here
        vec2 q = vec2(x, reach);
        vec2 at = clamp(vec2(uv.x, reach), vec2(0.006), vec2(0.994)) * 0.25;
        vec2 t = 1.5 / iResolution.xy;
        float h = texture(iChannel0, at).r;
        vec2 slope = vec2(texture(iChannel0, at + vec2(t.x, 0.0)).r, texture(iChannel0, at + vec2(0.0, t.y)).r) - h;
        float near = shore - uv.y;
        float calm = sin(near * (110.0 - near * 180.0) - iTime * 2.6 + sin(uv.x * 9.0 + iTime * 0.7) * 2.0)
                   * sin(uv.x * 23.0 + near * 60.0 + iTime * 1.1);
        vec2 bend = slope * mix(0.1, 0.8, mando2) + vec2(calm * (0.004 + near * 0.06) * (0.3 + 1.4 * mando3), calm * 0.006);
        vec4 c = standing(q + bend);
        vec3 water = hueShift(mix(vec3(0.75, 0.8, 0.85), vec3(0.25, 0.65, 1.0), mando4));
        color = c.rgb * c.a * water * (1.05 - 0.55 * depth) * mix(0.75, 1.0, iCamera.y);
        float light = dot(slope, vec2(5.0, 9.0)) * mix(0.5, 2.0, mando2) * smoothstep(0.0, 0.05, near);
        vec3 glint = hueShift(vec3(0.35, 0.65, 1.0));
        color += glint * (pow(clamp(light, 0.0, 1.0), 1.5) * 0.9 + clamp(abs(h) * 0.5 - 0.04, 0.0, 0.3));
        float thin = smoothstep(0.8, 1.05, calm + 0.35 * sin(near * 190.0 - iTime * 1.7 + 3.0 * sin(uv.x * 17.0 + near * 31.0)));
        color += glint * (thin * (0.05 + 0.3 * mando3) * (0.3 + mando4) + 0.035 * mando4 * (1.0 - depth)) * iCamera.x;
    }
    color += hueShift(vec3(0.3, 0.6, 1.0)) * smoothstep(0.004, 0.0, abs(uv.y - shore)) * 0.45 * iCamera.x;
    fragColor = vec4(color * (0.35 + level), 1.0);
}
