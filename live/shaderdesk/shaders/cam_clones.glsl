// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Clones
// Mando: 1 = Dancers
// Mando: 2 = Delay
// Mando: 3 = Spread
// Mando: 4 = Colour
// The person becomes a dance crew: copies side by side and further back, smaller, tinted and each
// one a little later in time. Without a cut-out the copies are a stack of video cards.
//! iChannel0 = camera
//! iChannel1 = camera:past

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}

// One dancer: x place, size, height of the floor, rank in time, mirrored, its colour.
void dancer(inout vec3 col, vec2 uv, float dx, float scale, float ground, float rank, bool flip,
            vec3 paint, float dim) {
    vec2 q = vec2((uv.x - 0.5 - dx) / scale, (uv.y - ground) / scale);
    if (flip) q.x = -q.x;
    q.x += 0.5;
    bool cut = iCamera.y > 0.5;
    float half_ = cut ? 0.55 : 0.25;
    if (abs(q.x - 0.5) > half_ + 0.02 || q.y < 0.0 || q.y > 1.0) return;
    vec4 c = rank < 0.5 ? camera(q) : cameraPast(q, rank * mix(0.0, 0.17, mando2));
    float mask = c.a, frame = 0.0;
    if (!cut) {
        float aspect = iResolution.x / iResolution.y;
        vec2 d = abs(vec2((q.x - 0.5) * aspect, q.y - 0.5)) - vec2(0.25 * aspect, 0.48) + 0.04;
        float sd = (length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - 0.04) * scale;
        mask = smoothstep(0.003, -0.001, sd) * step(0.01, c.a) * iCamera.x;
        frame = smoothstep(0.008, 0.004, abs(sd + 0.006));
    }
    float l = luma(c.rgb);
    float amount = rank < 0.5 ? 0.0 : clamp(mando4 * 1.7, 0.0, 1.0);
    vec3 skin = mix(c.rgb, paint * (0.12 + 1.45 * l), amount) * dim;
    if (rank < 0.5) skin = clamp((c.rgb - 0.5) * 1.1 + 0.52, 0.0, 1.0);
    skin = mix(skin, paint * max(dim, 0.7), frame);
    col = mix(col, skin, mask);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float spread = 0.60 + 0.60 * mando3;
    vec3 pink = hueShift(vec3(1.0, 0.12, 0.55)), cyan = hueShift(vec3(0.05, 0.80, 1.0));
    vec3 amber = hueShift(vec3(1.0, 0.62, 0.04)), lime = hueShift(vec3(0.35, 1.0, 0.25));
    vec3 violet = hueShift(vec3(0.55, 0.30, 1.0));
    float hop = 0.012 * iBand1;
    vec3 col = vec3(0.0);
    // Back row first.
    if (mando1 > 0.3) {
        dancer(col, uv, -0.44 * spread, 0.46, 0.45 + hop, 4.0, false, violet, 0.62);
        dancer(col, uv,  0.44 * spread, 0.46, 0.45 + hop, 4.0, true,  violet, 0.62);
        dancer(col, uv, -0.14 * spread, 0.49, 0.47 + hop, 3.0, true,  lime, 0.68);
        dancer(col, uv,  0.14 * spread, 0.49, 0.47 + hop, 3.0, false, lime, 0.68);
    }
    if (mando1 > 0.75) {
        dancer(col, uv, -0.42 * spread, 0.64, 0.17, 2.0, true,  amber, 0.80);
        dancer(col, uv,  0.42 * spread, 0.64, 0.17, 2.0, false, amber, 0.80);
    }
    dancer(col, uv, -0.31 * spread, 0.70, 0.14 + hop, 1.5, true,  pink, 0.95);
    dancer(col, uv,  0.31 * spread, 0.70, 0.14 + hop, 1.5, false, cyan, 0.95);
    dancer(col, uv, 0.0, 0.84, 0.0, 0.0, false, vec3(1.0), 1.0);
    fragColor = vec4(col, 1.0);
}
