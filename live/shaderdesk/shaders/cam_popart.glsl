// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Pop Art
// Mando: 1 = Grid 2x2 or 3x2
// Mando: 2 = Colour tempo
// Mando: 3 = Background colour
// Mando: 4 = Ink weight
// Four or six of you side by side like silk screen prints, each in its own loud flat colours.
// The colours change on the beat, one set passing to the next tile.
//! iChannel0 = camera

vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
// Six prints: background, shadow ink, middle ink, light ink, cloth and skin accent.
void print_(int n, out vec3 back, out vec3 low, out vec3 middle, out vec3 high) {
    if (n == 0)      { back = vec3(0.98, 0.10, 0.48); low = vec3(0.16, 0.04, 0.35); middle = vec3(0.00, 0.72, 0.80); high = vec3(1.00, 0.92, 0.16); }
    else if (n == 1) { back = vec3(0.04, 0.55, 0.92); low = vec3(0.25, 0.02, 0.16); middle = vec3(0.96, 0.22, 0.12); high = vec3(1.00, 0.80, 0.70); }
    else if (n == 2) { back = vec3(1.00, 0.78, 0.02); low = vec3(0.05, 0.10, 0.40); middle = vec3(0.90, 0.10, 0.55); high = vec3(0.75, 1.00, 0.90); }
    else if (n == 3) { back = vec3(0.10, 0.75, 0.30); low = vec3(0.22, 0.00, 0.30); middle = vec3(1.00, 0.45, 0.00); high = vec3(1.00, 0.96, 0.70); }
    else if (n == 4) { back = vec3(0.52, 0.12, 0.85); low = vec3(0.00, 0.14, 0.20); middle = vec3(0.10, 0.80, 0.45); high = vec3(1.00, 0.70, 0.90); }
    else             { back = vec3(0.98, 0.34, 0.02); low = vec3(0.12, 0.00, 0.22); middle = vec3(0.20, 0.35, 0.95); high = vec3(0.85, 1.00, 0.20); }
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float px = iResolution.y / 600.0;
    vec2 grid = mando1 > 0.65 ? vec2(3.0, 2.0) : vec2(2.0, 2.0);
    vec2 g = uv * grid;
    vec2 tile = min(floor(g), grid - 1.0);
    vec2 f = g - tile;
    // Every tile shows the whole height; narrower tiles crop the sides.
    float squeeze = grid.y / grid.x;
    vec2 t = vec2(0.5 + (f.x - 0.5) * squeeze, f.y);
    vec2 perPx = vec2(squeeze, 1.0) * grid / iResolution.xy;    // one screen pixel in camera uv
    vec2 e = perPx * (0.6 + 1.4 * mando4) * px;

    vec4 c0 = see(t);
    vec4 c1 = see(t + e), c2 = see(t - e);
    vec4 c3 = see(t + vec2(e.x, -e.y)), c4 = see(t + vec2(-e.x, e.y));
    float l1 = lum(c1.rgb) * c1.a, l2 = lum(c2.rgb) * c2.a, l3 = lum(c3.rgb) * c3.a, l4 = lum(c4.rgb) * c4.a;
    float ink = smoothstep(0.20, 0.42, length(vec2(l1 - l2, l3 - l4)));
    ink = max(ink, smoothstep(0.5, 1.0, max(abs(c1.a - c2.a), abs(c3.a - c4.a))));
    vec4 c = (c0 * 2.0 + c1 + c2 + c3 + c4) / 6.0;
    float l = lum(c.rgb);

    // The beat: at most two changes a second, the sets walking from tile to tile.
    float tempo = 0.25 + 1.75 * mando2;
    float beat = floor(mod(iTime * tempo, 600.0));
    int n = int(mod(tile.x + (1.0 - tile.y) * grid.x + beat, 6.0));
    vec3 back, low, middle, high;
    print_(n, back, low, middle, high);

    // Strong colours (a shirt, lips) get another ink than plain ones, so clothes read apart from skin.
    float sat = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
    float warm = c.r - c.b;
    vec3 col = l < 0.30 ? low : l < 0.55 ? middle : high;
    if (sat > 0.42 && l > 0.22) col = warm > 0.0 ? mix(middle, back.gbr, step(0.55, l)) : mix(low, back.brg, step(0.35, l));
    if (iCamera.y < 0.5) {
        // A whole room: greys take the paper colour, so that faces and arms stand apart from the wall.
        if (sat < 0.20 && l > 0.30) col = l < 0.68 ? back : high;
        else if (warm > 0.18 && l > 0.42) col = high;
    }
    float inkAmount = ink * smoothstep(0.0, 0.25, mando4);
    col = mix(col, vec3(0.03, 0.0, 0.05), inkAmount);

    if (iCamera.y > 0.5) {
        float inside = smoothstep(0.35, 0.65, c0.a);
        vec3 bg = back * clamp(mando3 * 1.7, 0.0, 1.0);
        // A shifted shadow of the figure, the misregistered screen.
        float shadow = smoothstep(0.35, 0.65, see(t - vec2(14.0, -8.0) * px * perPx).a);
        bg = mix(bg, low * clamp(mando3 * 2.0, 0.0, 1.0), shadow);
        col = mix(bg, col, max(inside, inkAmount * step(0.05, c.a)));
    }

    // The newest tile colour lands with a short swell, never a flash.
    float since = fract(iTime * tempo);
    col *= 0.94 + 0.10 * exp(-since * 6.0) + 0.10 * iBand1 + 0.12 * iOnset1;
    vec2 edge = min(f, 1.0 - f) * iResolution.xy / grid;
    col *= smoothstep(3.0 * px, 4.5 * px, min(edge.x, edge.y));
    fragColor = vec4(clamp(turnHue(col) * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
