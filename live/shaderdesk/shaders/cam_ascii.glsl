// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera ASCII
// Mando: 1 = Letter size
// Mando: 2 = Green or true colour
// Mando: 3 = Rain
// Mando: 4 = Edge strokes
// You typed out in glowing letters and symbols, like an old terminal: thicker signs where the light is,
// slashes and bars along your outlines and a soft rain of brighter letters.
//! iChannel0 = camera

vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
// Signs from thin to heavy, 5x5 dots each, the lowest bit at the upper left:
//   .  :  -  +  =  o  &  #  8  @
int sign_(int n) {
    return n == 0 ? 131072 : n == 1 ? 131200 : n == 2 ? 14336 : n == 3 ? 145536 : n == 4 ? 459200
         : n == 5 ? 469440 : n == 6 ? 23386406 : n == 7 ? 11512810 : n == 8 ? 15252014 : 31520622;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = iResolution.y / 600.0;
    float s = floor(mix(10.0, 22.0, mando1) * px + 0.5);
    vec2 g = fragCoord / s;
    vec2 cell = floor(g), f = g - cell;
    vec2 uv = (cell + 0.5) * s / iResolution.xy;
    vec2 e = 0.42 * s / iResolution.xy;

    vec4 c = see(uv);
    bool cut = iCamera.y > 0.5;
    vec4 a = see(uv + vec2(e.x, 0.0)), b = see(uv - vec2(e.x, 0.0));
    vec4 u = see(uv + vec2(0.0, e.y)), d = see(uv - vec2(0.0, e.y));
    float cover = (2.0 * c.a + a.a + b.a + u.a + d.a) / 6.0;
    if (cut && cover < 0.25) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    float la = lum(a.rgb) * a.a, lb = lum(b.rgb) * b.a, lu = lum(u.rgb) * u.a, ld = lum(d.rgb) * d.a;
    float l = (2.0 * lum(c.rgb) * c.a + la + lb + lu + ld) / (6.0 * max(cover, 0.25));

    // Inside a cut-out even black clothes get a solid sign; a room keeps its dark parts dark.
    float tone = cut ? 0.50 + 0.50 * smoothstep(0.08, 0.68, l) : smoothstep(0.04, 0.78, l);
    int n = int(clamp(tone * 10.0, 0.0, 9.0));
    int bits = !cut && l < 0.045 ? 0 : sign_(n);

    // Where an edge crosses the cell, a stroke that runs along it.
    vec2 grad = vec2(la - lb, lu - ld) + (cut ? vec2(a.a - b.a, u.a - d.a) * 0.6 : vec2(0.0));
    float strong = length(grad);
    bool stroke_ = strong > mix(0.70, 0.14, mando4) && mando4 > 0.02;
    if (stroke_) {
        float way = fract(atan(grad.y, grad.x + 1e-5) / 3.14159265) * 4.0;     // of the change of light
        int k = int(mod(floor(way + 0.5), 4.0));
        bits = k == 0 ? 4329604 : k == 1 ? 17043521 : k == 2 ? 31744 : 1118480; // |  \  -  /
        if (cut)                                        // twice as fat, so that thin legs still read
            bits = k == 0 ? 6494406 : k == 1 ? 26097891 : k == 2 ? 1047552 : 3390360;
    }

    // Each letter in its box of 6x6 dots, five of them used.
    vec2 q = f * 6.0 - vec2(0.5);
    ivec2 dot_ = ivec2(floor(q.x), floor(q.y));
    float on = 0.0;
    if (dot_.x >= 0 && dot_.x < 5 && dot_.y >= 0 && dot_.y < 5) {
        on = float((bits >> ((4 - dot_.y) * 5 + dot_.x)) & 1);
        vec2 inner = abs(fract(q) - 0.5);
        on *= 0.65 + 0.35 * smoothstep(0.56, 0.36, max(inner.x, inner.y));
    }

    // Rain: in every column a brighter head falls, with a tail above it.
    float speed_ = 0.25 + 0.35 * hash(vec2(cell.x, 3.0));
    float fall = fract((cell.y + 0.5) * s / iResolution.y * 0.9 + mod(iTime * speed_, 100.0) + hash(vec2(cell.x, 9.0)));
    float tail = exp(-fall * 7.0) * mando3 * 2.0;
    float head = step(fall, s / iResolution.y * 1.1) * step(0.02, mando3);

    vec3 green = vec3(0.16, 1.00, 0.34);
    float high = max(c.r, max(c.g, c.b));
    vec3 own = c.rgb / max(high, 0.05) * (0.42 + 0.66 * smoothstep(0.0, 0.8, high));
    own = mix(vec3(lum(own)), own, 1.35);
    if (cut) own *= max(1.0, 0.80 / max(0.42 + 0.66 * smoothstep(0.0, 0.8, high), 0.1));    // dark clothes stay lit
    float real = smoothstep(0.52, 0.80, mando2);
    float glow = cut ? 0.12 + 0.93 * tone : 0.28 + 0.80 * tone;
    vec3 ink = mix(green * (glow + (stroke_ ? 0.30 : 0.0)), own, real);
    ink *= 0.82 + 0.45 * tail + 0.30 * iBand1 + 0.5 * iOnset1 * step(0.7, hash(cell));
    ink = mix(ink, vec3(0.85, 1.0, 0.90), head * 0.75);

    // A faint glow of the sign's own box, so that the figure holds together from the street.
    vec3 color = ink * (on + (cut ? 0.20 : 0.10 * (0.3 + tone)) * float(bits != 0));
    fragColor = vec4(clamp(turnHue(color) * (0.33 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
