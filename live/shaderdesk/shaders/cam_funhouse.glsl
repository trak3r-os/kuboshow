// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Funhouse
// Mando: 1 = Mirror
// Mando: 2 = Distortion
// Mando: 3 = Changing speed
// Mando: 4 = Frame light
// The distorting mirrors of a fairground: fat, thin, wavy and pinched, one melting into the next.
//! iChannel0 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
float bump(float x, float width) { return exp(-x * x / (width * width)); }
// Where in the picture mirror `n` looks for the point uv; `s` is how strong it bends.
vec2 mirror(int n, vec2 uv, float s) {
    float x = uv.x - 0.5, y = uv.y;
    if (n == 0) {           // fat: a big belly and short legs
        x *= 1.0 - 0.62 * s * bump(y - 0.45, 0.27);
        y += 0.09 * s * sin(6.2831853 * y);
    } else if (n == 1) {    // thin: a stick with endless legs
        x *= 1.0 + 1.5 * s;
        y = mix(y, y * y * (3.0 - 2.0 * y) * 0.35 + pow(y, 1.7) * 0.65, s);
    } else if (n == 2) {    // wavy
        x += 0.085 * s * sin(y * 19.0 - iTime * 2.4);
        y += 0.018 * s * sin(x * 17.0 + iTime * 1.7);
    } else {                // pinched: huge head, wasp waist, big feet
        x *= (1.0 + 2.2 * s * bump(y - 0.46, 0.13)) * (1.0 - 0.5 * s * bump(y - 0.83, 0.17)) * (1.0 - 0.45 * s * bump(y, 0.16));
        y -= 0.07 * s * bump(y - 0.77, 0.16);
    }
    return vec2(x + 0.5, y);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    float where_ = mando1 * 4.0 + iTime * mando3 * 0.28;
    int first = int(mod(floor(where_), 4.0));
    float blend = smoothstep(0.7, 1.0, fract(where_));
    float s = mando2 * 1.5 * (1.0 + 0.12 * iBand1 + 0.1 * sin(iTime * 1.3));
    vec2 at = mirror(first, uv, s);
    if (blend > 0.0) at = mix(at, mirror((first + 1) % 4, uv, s), blend);
    if (iCamera.y < 0.5) at = 1.0 - abs(1.0 - mod(at, 2.0));
    vec4 c = camera(at);
    vec3 color = c.rgb * c.a;

    // The frame of the mirror, with its bulbs, and two soft reflections on the glass.
    vec2 q = vec2(min(uv.x, 1.0 - uv.x) * aspect, min(uv.y, 1.0 - uv.y));
    float edge = min(q.x, q.y);
    float band = smoothstep(0.042, 0.036, edge);
    color *= 1.0 - band;
    color += hueShift(vec3(0.55, 0.3, 0.06)) * band * mando4 * (0.45 + 0.55 * smoothstep(0.0, 0.02, edge) * smoothstep(0.042, 0.022, edge));
    float along = q.x < q.y ? uv.y : uv.x * aspect;
    float bulb = length(vec2(fract(along * 9.0) - 0.5, (edge - 0.02) * 9.0));
    float lit = 0.55 + 0.45 * sin(floor(along * 9.0) * 2.1 - iTime * 5.0);
    color += hueShift(vec3(1.0, 0.82, 0.45)) * smoothstep(0.17, 0.08, bulb) * lit * mando4 * 2.0;
    float streak = uv.x * aspect * 0.8 - uv.y * 0.45 + 0.03 * sin(uv.y * 5.0 + iTime * 0.4);
    float glass = smoothstep(0.09, 0.0, abs(streak - 0.12)) + 0.6 * smoothstep(0.03, 0.0, abs(streak - 0.27));
    color += vec3(0.5, 0.7, 1.0) * glass * 0.07 * (1.0 - band) * (1.0 - 0.7 * c.a * iCamera.y);
    fragColor = vec4(color * iCamera.x * (0.35 + level), 1.0);
}
