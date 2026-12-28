// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Giant
// Mando: 1 = How many follow
// Mando: 2 = Light inside
// Mando: 3 = Shadow on the wall
// Mando: 4 = Rays
// A giant behind the house: lamps shine out of every window and the body is a black shape that covers them, while its
// long coloured shadows sweep the wall outside.
//! iChannel0 = camera
//! iChannel1 = camera:flow
//! iChannel2 = contours
//! iChannel3 = camera:past

float shape(vec2 uv) { return iCamera.y > 0.5 ? camera(uv).a : smoothstep(0.25, 0.6, cameraSoft(uv)); }
float older(vec2 uv, float age) {
    vec4 c = cameraPast(uv, age);
    return iCamera.y > 0.5 ? c.a : 0.0;
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y, d = contourDistance(uv);
    vec3 edge = contourEdge(uv);
    vec3 warm = hueShift(mix(vec3(1.0, 0.50, 0.14), vec3(1.0, 0.78, 0.40), 0.5 + 0.5 * sin(iTime * 0.7 + edge.y * 20.0)));
    vec3 cold = hueShift(vec3(0.12, 0.34, 1.0)), rose = hueShift(vec3(1.0, 0.10, 0.42));
    vec3 color;
    float follow = 0.35 * mando1;
    if (d < 0.0) {                                                  // through the window
        float inside = smoothstep(0.0, -0.006, d);
        float body = shape(uv);
        float ghost = max(older(uv, follow) * 0.6, older(uv, follow * 2.0) * 0.35) * (1.0 - body);
        float lamp = (0.35 + 1.0 * mando2) * (0.72 + 0.28 * smoothstep(0.0, -0.10, d)) * (0.85 + 0.4 * iBand1);
        float rim = cameraSoft(uv) * (1.0 - body);
        color = warm * lamp * (1.0 - ghost) * (1.0 - 0.96 * body) + (vec3(1.0, 0.9, 0.7) * rim * 0.35) * lamp;
        color *= inside;
    } else {                                                        // on the wall
        vec2 from = vec2(0.5, 0.42);
        // Two lamps near the ground on both sides: each one throws the shadow the other way, bigger than the body.
        vec2 a = (uv - vec2(0.5, 0.0)) / vec2(1.25, 1.25) + vec2(0.5 + 0.07, 0.0);
        vec2 b = (uv - vec2(0.5, 0.0)) / vec2(1.25, 1.25) + vec2(0.5 - 0.07, 0.0);
        float sa = shape(a), sb = shape(b);
        float wall = (0.16 + 0.10 * uv.y) * mando3 * 2.0 * smoothstep(1.05, 0.35, length((uv - from) * vec2(aspect, 1.0)));
        color = (cold * (1.0 - sa) + rose * (1.0 - sb)) * wall * iCamera.x;
        float stripe = 0.6 + 0.4 * sin(atan(uv.y - from.y, (uv.x - from.x) * aspect) * 26.0 + iTime * 0.6);
        color += warm * exp(-d * mix(55.0, 16.0, mando4)) * (0.30 + 0.75 * mando4) * stripe * (0.8 + 0.5 * iOnset1);
    }
    fragColor = vec4(color, 1.0);
}
