// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera LED Wall
// Mando: 1 = Lamp size
// Mando: 2 = Background show
// Mando: 3 = RGB split
// Mando: 4 = Bloom
// A giant wall of round lamps, each with its red, green and blue lights: you shine on it, big and bright,
// while slow rings of colour run behind you.
//! iChannel0 = camera

vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

vec3 shine(vec3 c) {                                        // what a lamp gives for a colour of the picture
    c = max(mix(vec3(lum(c)), c, 1.45), 0.0);
    return min(pow(c, vec3(1.1)) * 1.25 + 0.03, 1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = floor(mix(8.0, 22.0, mando1) * iResolution.y / 600.0 + 0.5);
    // The lamps are centred on the screen; every other row is shifted by half a lamp.
    float row = floor(fragCoord.y / px);
    float offset = mod(row, 2.0) * 0.5;
    vec2 cell = vec2(floor(fragCoord.x / px - offset), row);
    vec2 centre = (cell + vec2(0.5 + offset, 0.5)) * px;
    vec2 q = (fragCoord - centre) / px;                     // -0.5..0.5
    vec2 uv = fragCoord / iResolution.xy;
    vec2 at = centre / iResolution.xy;
    bool cut = iCamera.y > 0.5 || iCamera.x < 0.01;

    vec4 c = camera(at);
    float person = cut ? c.a : iCamera.x;

    // The show behind: rings that leave the middle, a kick on each beat.
    vec2 m = (at - vec2(0.5, 0.42)) * vec2(iResolution.x / iResolution.y, 1.0);
    float r = length(m);
    float wave = 0.5 + 0.5 * sin(r * 17.0 - iTime * 2.6);
    wave = wave * wave * wave;
    vec3 show = 0.5 + 0.5 * cos(vec3(0.0, 2.1, 4.2) + r * 4.0 - iTime * 0.35 + 3.6);
    show *= show * wave * mando2 * (0.42 + 0.35 * iBand1 + 0.3 * iOnset1);

    vec3 own = shine(c.rgb);
    if (!cut) own *= own * 0.45 + 0.55;                     // the whole picture: keep the shadows dark
    vec3 lit = mix(show, own, person);
    lit = max(lit, vec3(0.022));                            // a lamp that is off is still there

    // Three lights in each lamp, a little apart.
    float apart = 0.34 * mando3 * (1.25 - 0.5 * mando3);
    float rad = 0.45 - apart * 0.42;
    float soft = 1.2 / px;
    vec3 dist = vec3(length(q - apart * vec2(0.0, 0.62)),
                     length(q - apart * vec2(-0.54, -0.31)),
                     length(q - apart * vec2(0.54, -0.31)));
    vec3 dots = 1.0 - smoothstep(vec3(rad - soft), vec3(rad + soft), dist);
    vec3 core = 1.0 + 0.45 * max(1.0 - dist / rad, 0.0);
    vec3 color = lit * dots * core;

    // Bloom: the light of the neighbourhood spills over the gaps.
    vec2 step_ = vec2(px * 1.4) / iResolution.xy;
    vec3 glow = vec3(0.0);
    for (int i = 0; i < 4; i++) {
        vec2 o = i == 0 ? vec2(1.0, 0.35) : i == 1 ? vec2(-1.0, -0.35) : i == 2 ? vec2(-0.35, 1.0) : vec2(0.35, -1.0);
        vec4 n = camera(uv + o * step_);
        glow += n.rgb * (cut ? n.a : iCamera.x);
    }
    glow *= 0.25;
    glow = max(mix(vec3(lum(glow)), glow, 1.6), 0.0);
    color += (glow * 0.75 + lit * 0.12 * max(1.0 - 1.4 * length(q), 0.0)) * mando4 * (1.1 - 0.35 * mando4) * (1.0 - 0.6 * dots);

    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
