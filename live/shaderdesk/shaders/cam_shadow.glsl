// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Shadow
// Mando: 1 = Lamp spread
// Mando: 2 = Shadow size
// Mando: 3 = Lamp movement
// Mando: 4 = Soft edges
// A shadow theatre: the person becomes a huge shadow on a lit wall, thrown by three coloured lamps,
// so the shadows overlap in cyan, magenta, yellow and black.
//! iChannel0 = camera

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return clamp(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0, 1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y);
    bool cut = iCamera.y > 0.5;

    float size_ = 0.78 + 0.50 * mando2;
    float blur = 0.001 + 0.012 * mando4;
    vec3 wall, block;
    for (int i = 0; i < 3; i++) {
        float k = float(i) - 1.0;
        // Each lamp swings on its own: its shadow slides and grows.
        float swing = sin(iTime * (0.55 + 0.17 * float(i)) + float(i) * 2.2) * mando3;
        float shift = k * (0.02 + 0.20 * mando1) + swing * 0.07;
        float scale = size_ * (1.0 + 0.09 * k * swing + 0.03 * k);
        vec2 s = vec2((uv.x - 0.5 - shift) / scale + 0.5, uv.y / scale);
        vec2 e = vec2(blur / aspect, blur * 0.6);
        vec4 a = camera(s + e), b = camera(s - e);
        float shade;
        if (cut) shade = 0.5 * (a.a + b.a);
        else shade = 1.0 - smoothstep(0.20, 0.56, 0.5 * (luma(a.rgb) + luma(b.rgb)));
        block[i] = shade * step(0.001, a.a + b.a);

        // The pool of light of this lamp on the wall.
        vec2 aim = p - vec2(-k * 0.20 - swing * 0.10, 0.50);
        float pool = smoothstep(0.98, 0.10, length(aim * vec2(0.82, 1.0)));
        wall[i] = pool * (0.92 + 0.08 * sin(iTime * 7.0 + k * 4.0) * sin(iTime * 2.9));
    }
    wall *= 1.0 + 0.3 * vec3(iBand1, iBand2, iBand3);

    vec3 color = wall * (1.0 - 0.98 * block);

    // The three lamps themselves, on the ground.
    for (int i = 0; i < 3; i++) {
        float k = float(i) - 1.0;
        vec2 at = p - vec2(k * 0.34, 0.012);
        float bulb = exp(-dot(at * vec2(1.0, 1.7), at * vec2(1.0, 1.7)) * 900.0);
        color[i] += bulb * 1.2;
    }
    color = hueShift(clamp(color, 0.0, 1.0)) * (0.25 + 0.75 * iCamera.x);
    fragColor = vec4(color, 1.0);
}
