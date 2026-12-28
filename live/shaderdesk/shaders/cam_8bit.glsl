// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera 8 Bit
// Mando: 1 = Pixel size
// Mando: 2 = Palette
// Mando: 3 = Scenery
// Mando: 4 = Dithering
// You as the hero of an eighties video game: big square pixels, a bright one-pixel outline, stars and
// a brick floor. The palette knob picks a green handheld, a 16-colour home computer or a 4-colour PC.
//! comun
float bigPixel() { return max(2.0, floor(mix(4.0, 14.0, mando1) * iResolution.y / 600.0 + 0.5)); }
int palette() { return mando2 < 0.33 ? 0 : mando2 > 0.67 ? 2 : 1; }
vec3 handheld(int i) {
    const vec3 g[4] = vec3[4](vec3(0.03, 0.13, 0.05), vec3(0.10, 0.36, 0.16), vec3(0.40, 0.66, 0.08), vec3(0.82, 0.95, 0.30));
    return g[i];
}

//! pasada A
//! iChannel0 = camera
// One texel for each big pixel, in the lower left corner of the buffer.
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float hash(vec2 p) {                                        // of the bits: it stays good after hours of show
    uvec2 q = floatBitsToUint(p);
    uint n = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    n = (n ^ (n >> 16)) * 2246822519u;
    n = (n ^ (n >> 13)) * 3266489917u;
    return float(n >> 8) / 16777216.0;
}
float bayer(ivec2 p) {
    const int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[(p.y & 3) * 4 + (p.x & 3)]) + 0.5) / 16.0 - 0.5;
}

vec3 quantise(vec3 c, float d, int mode) {
    d *= 2.0 * mando4;
    if (mode == 0) {
        float y = clamp((lum(c) - 0.5) * 1.35 + 0.55, 0.0, 1.0);
        return handheld(int(clamp(floor(y * 3.0 + 0.5 + d * 0.8), 0.0, 3.0)));
    }
    if (mode == 2) {
        float y = (lum(c) - 0.5) * 1.3 + 0.52 + d * 0.22;
        if (y < 0.22) return vec3(0.0);
        if (y > 0.76) return vec3(1.0);
        return c.r > c.b + 0.04 - d * 0.1 ? vec3(1.0, 0.25, 0.95) : vec3(0.20, 0.95, 1.0);
    }
    const vec3 pal[16] = vec3[16](
        vec3(0.0), vec3(1.0), vec3(0.72, 0.18, 0.18), vec3(0.45, 0.85, 0.85),
        vec3(0.62, 0.25, 0.70), vec3(0.28, 0.70, 0.25), vec3(0.20, 0.16, 0.68), vec3(0.93, 0.93, 0.42),
        vec3(0.82, 0.48, 0.14), vec3(0.42, 0.26, 0.04), vec3(0.95, 0.48, 0.44), vec3(0.27),
        vec3(0.50), vec3(0.62, 1.0, 0.56), vec3(0.45, 0.45, 0.95), vec3(0.74));
    c = clamp(mix(vec3(lum(c)), c, 1.35), 0.0, 1.0);
    c = clamp((c - 0.5) * 1.12 + 0.53 + d * 0.16, 0.0, 1.0);
    float best = 100.0;
    vec3 out_ = vec3(0.0);
    for (int i = 0; i < 16; i++) {
        vec3 e = c - pal[i];
        float dist = dot(e * e, vec3(2.0, 4.0, 3.0));
        if (dist < best) { best = dist; out_ = pal[i]; }
    }
    return out_;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = bigPixel();
    vec2 cell = floor(fragCoord);
    vec2 one = px / iResolution.xy;
    vec2 uv = (cell + 0.5) * one;
    vec2 grid = ceil(iResolution.xy / px);
    fragColor = vec4(0.0, 0.0, 0.0, 1.0);
    if (cell.x >= grid.x || cell.y >= grid.y) return;
    int mode = palette();
    bool cut = iCamera.y > 0.5 || iCamera.x < 0.01;
    float d = bayer(ivec2(cell));
    vec4 c = camera(uv);
    vec3 color = vec3(0.0);

    if (!cut || c.a > 0.5) {
        color = quantise(c.rgb, d, mode) * iCamera.x;
    } else {
        float near = max(max(camera(uv + vec2(one.x, 0.0)).a, camera(uv - vec2(one.x, 0.0)).a),
                         max(camera(uv + vec2(0.0, one.y)).a, camera(uv - vec2(0.0, one.y)).a));
        vec3 edge = mode == 0 ? handheld(3) : mode == 2 ? vec3(1.0) : vec3(0.62, 0.72, 1.0);
        if (near > 0.5) {
            color = edge;
        } else {
            vec3 star = mode == 0 ? handheld(2) : mode == 2 ? vec3(0.2, 0.95, 1.0) : vec3(0.93, 0.93, 0.42);
            vec3 brickA = mode == 0 ? handheld(2) : mode == 2 ? vec3(1.0, 0.25, 0.95) : vec3(0.72, 0.30, 0.14);
            vec3 cloud = mode == 0 ? handheld(1) : mode == 2 ? vec3(0.1, 0.45, 0.5) : vec3(0.20, 0.16, 0.55);
            float amount = smoothstep(0.0, 0.1, mando3);
            // Drifting clouds made of circles.
            if (mando3 > 0.3) {
                float cx = cell.x + floor(iTime * 2.5);
                float span = 34.0, k = floor(cx / span);
                vec2 q = vec2(mod(cx, span) - 17.0, cell.y - floor(grid.y * (0.68 + 0.2 * hash(vec2(k, 2.0)))));
                float puff = min(min(length(q) - 4.5, length(q - vec2(5.0, -1.0)) - 3.5), length(q + vec2(5.0, 1.0)) - 3.2);
                if (puff < 0.0 && q.y > -3.0 && hash(vec2(k, 7.0)) < mando3 + 0.2) color = cloud;
            }
            // Stars that twinkle slowly; bass makes a few more of them appear.
            vec2 sk = floor(cell / 7.0);
            float r = hash(sk);
            vec2 at = floor(vec2(hash(sk + 3.1), hash(sk + 8.7)) * 5.0) + 1.0;
            vec2 rel = abs(cell - sk * 7.0 - at);
            float big = step(0.5, fract(iTime * 0.45 + r * 13.0));
            if (r < 0.28 * mando3 * (1.0 + iBand1) && (rel.x + rel.y < 0.5 || (rel.x + rel.y < 1.5 && big > 0.0)))
                color = star * (0.6 + 0.4 * big);
            // Brick floor.
            if (mando3 > 0.2 && cell.y < 6.0) {
                float row = floor(cell.y / 3.0);
                float mortar = max(step(mod(cell.y, 3.0), 0.5), step(mod(cell.x + row * 4.0, 8.0), 0.5));
                color = mortar > 0.0 ? vec3(0.0) : brickA * (cell.y > 4.5 ? 1.0 : 0.6);
            }
            color *= amount * mix(0.45, 1.0, iCamera.x);
        }
    }
    fragColor = vec4(color, 1.0);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=cercano
vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = bigPixel();
    vec3 color = texelFetch(iChannel0, ivec2(fragCoord / px), 0).rgb;
    vec2 f = mod(fragCoord, px);                            // the dark seam between the pixels of an old screen
    if (palette() == 0 && (f.x < 1.0 || f.y < 1.0)) color *= 0.55;
    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
