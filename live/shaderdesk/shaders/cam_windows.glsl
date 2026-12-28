// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Windows
// Mando: 1 = Delay between windows
// Mando: 2 = Colour of each window
// Mando: 3 = Light of the room
// Mando: 4 = Frames
// Somebody huge dances inside the house: they are seen only through the windows, and each window lives in its own
// moment, so the dance runs from one to the next. The wall stays black except for the light on the frames.
//! iChannel0 = camera
//! iChannel1 = camera:past
//! iChannel2 = contours

vec3 paint(float n) { return 0.5 + 0.5 * cos(6.2831853 * (n + vec3(0.02, 0.36, 0.68))); }

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float d = contourDistance(uv);
    vec3 edge = contourEdge(uv);
    float number = fract(edge.y * 7.13 + 0.17);             // each window a different one, always the same
    vec3 tint = hueShift(paint(edge.y * 1.7 + 0.03 * iTime));
    vec3 color = vec3(0.0);

    if (d < 0.004) {
        float age = 0.85 * mando1 * number;
        // Cut out, one giant would leave most windows empty: there is one behind each column.
        vec2 q = iCamera.y > 0.5 ? vec2(0.5 + (fract((uv.x - 0.5) / 0.36 + 0.5) - 0.5) * 0.36, uv.y) : uv;
        vec4 c = age < 0.02 ? camera(q) : cameraPast(q, age);
        float cut = mix(0.0, c.a, iCamera.y);
        // The room: warm light from above, a little brighter with the bass.
        vec3 room = mix(vec3(1.0, 0.62, 0.28), tint, 0.35 + 0.65 * mando2);
        room *= (0.10 + 0.55 * mando3) * (0.45 + 0.55 * smoothstep(-0.02, -0.14, d)) * (0.85 + 0.35 * iBand1);
        float luma = dot(c.rgb, vec3(0.299, 0.587, 0.114));
        vec3 person = mix(c.rgb * 1.15, luma * 1.7 * mix(vec3(1.0), tint, 0.8), mando2 * 0.75);
        color = mix(room * iCamera.x, person, iCamera.y > 0.5 ? cut : iCamera.x * 0.94);
        color *= smoothstep(0.004, -0.004, d);
    }
    float line = smoothstep(0.0075, 0.0025, abs(d - 0.004)) + 0.35 * exp(-max(d, 0.0) * 30.0) * step(0.0, d);
    color += tint * line * (0.25 + 1.1 * mando4) * (0.55 + 0.45 * iCamera.x) * (0.8 + 0.6 * iOnset1);
    fragColor = vec4(color, 1.0);
}
