// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera CCTV
// Mando: 1 = Grey / green / amber
// Mando: 2 = Noise
// Mando: 3 = Tracking margin
// Mando: 4 = Screen text size
// A security camera at night: grainy green picture, a tracking box whose corners follow whoever moves,
// a red recording dot, a running clock and a scan line.
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera
//! iChannel2 = camera:flow
// Two texels of memory. (0,0): middle and half size of the box. (1,0): how sure it is, how much moves.
// Only those two do any work.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    ivec2 at = ivec2(fragCoord);
    fragColor = vec4(0.0);
    if (at.y > 0 || at.x > 1) return;
    bool cut = iCamera.y > 0.5;
    vec2 lo = vec2(1.0), hi = vec2(0.0), m = vec2(0.0), m2 = vec2(0.0);
    float w = 0.0, moving = 0.0;
    for (int j = 0; j < 14; j++) for (int i = 0; i < 18; i++) {
        vec2 q = (vec2(float(i), float(j)) + 0.5) / vec2(18.0, 14.0);
        float mo = cameraMotion(q);
        moving += mo;
        float k = 0.0;
        if (cut) {
            if (camera(q).a > 0.6) { k = 1.0; lo = min(lo, q); hi = max(hi, q); }
        } else {
            k = smoothstep(0.25, 0.8, mo);
        }
        w += k;
        m += q * k;
        m2 += q * q * k;
    }
    vec4 box = texelFetch(iChannel0, ivec2(0, 0), 0);
    vec4 extra = texelFetch(iChannel0, ivec2(1, 0), 0);
    bool seen = w > 2.5;
    vec4 aim = box;
    if (seen) {
        if (cut) {
            aim = vec4((lo + hi) * 0.5, (hi - lo) * 0.5 + 0.5 / vec2(18.0, 14.0));
        } else {
            vec2 mean = m / w;
            aim = vec4(mean, sqrt(max(m2 / w - mean * mean, 0.0)) * 1.8 + 0.035);
        }
    }
    float dt = clamp(iTimeDelta, 0.0, 0.1);
    if (box.z <= 0.0) box = seen ? aim : vec4(0.5, 0.5, 0.22, 0.30);
    else box = mix(box, aim, 1.0 - exp(-dt * 9.0));
    if (at.x == 0) fragColor = box;
    else fragColor = vec4(mix(extra.r, seen ? 1.0 : 0.0, 1.0 - exp(-dt * 4.0)), min(moving / 45.0, 0.99), 0.0, 1.0);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=cercano
//! iChannel1 = camera
vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float hash(vec2 p) {                                        // of the bits: it stays good after hours of show
    uvec2 q = floatBitsToUint(p);
    uint n = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    n = (n ^ (n >> 16)) * 2246822519u;
    n = (n ^ (n >> 13)) * 3266489917u;
    return float(n >> 8) / 16777216.0;
}

// A 3 x 5 font: digits, then R E C A M.
const int FONT[15] = int[15](31599, 11415, 29671, 29391, 23497, 31183, 31215, 29266, 31727, 31695,
                             27565, 31143, 14627, 11245, 24557);
float glyph(vec2 p, int n) {                                // p in font dots from the lower left of the letter
    if (p.x < 0.0 || p.x >= 3.0 || p.y < 0.0 || p.y >= 5.0) return 0.0;
    ivec2 q = ivec2(p);
    return float((FONT[n] >> (q.y * 3 + 2 - q.x)) & 1);
}
float two(vec2 p, int value) {                              // two digits
    return glyph(p, (value / 10) % 10) + glyph(p - vec2(4.0, 0.0), value % 10);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float scale = iResolution.y / 600.0;
    vec4 box = texelFetch(iChannel0, ivec2(0, 0), 0);
    vec4 extra = texelFetch(iChannel0, ivec2(1, 0), 0);
    bool cut = iCamera.y > 0.5 || iCamera.x < 0.01;
    vec3 tube = mando1 < 0.5 ? mix(vec3(0.85, 0.92, 1.0), vec3(0.30, 1.0, 0.42), mando1 * 2.0)
                             : mix(vec3(0.30, 1.0, 0.42), vec3(1.0, 0.68, 0.18), mando1 * 2.0 - 1.0);

    // The picture, with the gain turned up as a camera does at night.
    vec4 c = camera(uv);
    float y = pow(clamp(lum(c.rgb) * 1.18, 0.0, 1.0), 1.25);
    float v = y * 1.05;
    if (cut) {
        vec2 g = abs(fract((uv - vec2(0.5, 0.0)) * vec2(iResolution.x / iResolution.y, 1.0) * 9.0) - 0.5);
        float grid = smoothstep(0.47, 0.5, max(g.x, g.y)) * 0.075;
        v = mix(grid + 0.012, 0.07 + y * 1.05, c.a * step(0.01, iCamera.x));
    }
    float grain = hash(floor(fragCoord / (2.0 * scale)) + floor(iTime * 18.0) * vec2(37.0, 17.0));
    v += (grain - 0.5) * mando2 * (0.10 + 0.28 * sqrt(v));
    v += (hash(vec2(floor(fragCoord.y / (3.0 * scale)), floor(iTime * 12.0))) - 0.5) * 0.06 * mando2;
    v *= 0.78 + 0.22 * sin(fragCoord.y * 1.5708 / scale);
    float scan = fract(uv.y + iTime * 0.17);
    v *= 1.0 + 0.45 * exp(-scan * 14.0);
    vec2 d = uv - 0.5;
    v *= clamp(1.25 - 1.5 * dot(d, d), 0.0, 1.0);
    vec3 color = tube * max(v, 0.0);

    // The tracking box: four corner brackets, a cross in the middle and how much moves beside it.
    vec2 mid = box.xy * iResolution.xy;
    vec2 half_ = (box.zw + 0.01 + 0.10 * mando3) * iResolution.xy;
    half_ = min(half_, iResolution.xy * 0.5 - 8.0 * scale);
    mid = clamp(mid, half_ + 6.0 * scale, iResolution.xy - half_ - 6.0 * scale);
    vec2 r = abs(fragCoord - mid) - half_;
    float arm = min(half_.x, half_.y) * 0.45;
    float thick = 6.0 * scale;
    float corner = step(max(r.x, r.y), thick * 0.5) * step(-thick * 0.5, max(r.x, r.y))
                 * step(-arm, r.x) * step(-arm, r.y);
    vec2 cr = abs(fragCoord - mid);
    float cross_ = step(min(cr.x, cr.y), 1.5 * scale) * step(5.0 * scale, max(cr.x, cr.y)) * step(max(cr.x, cr.y), 20.0 * scale);
    float sure = 0.25 + 0.75 * extra.r;
    vec3 mark = mix(tube, vec3(1.0), 0.55);
    float onMark = max(corner, cross_ * extra.r);
    color = mix(color, mark * sure, onMark);

    // Screen text. The font is only asked where there may be some.
    float dot_ = max(2.0, floor((2.0 + 9.0 * mando4) * scale));
    vec2 m = vec2(24.0, 22.0) * scale;
    vec2 label = vec2(mid.x + half_.x + 14.0 * scale, mid.y - 2.5 * dot_);      // beside the box
    if (label.x + 8.0 * dot_ > iResolution.x) label.x = max(mid.x - half_.x - 14.0 * scale - 7.0 * dot_, 0.0);
    vec2 near = fragCoord - label;
    bool band = fragCoord.y < m.y + 6.0 * dot_ || fragCoord.y > iResolution.y - m.y - 6.0 * dot_;
    if (mando4 > 0.04 && (band || (near.x > 0.0 && near.x < 8.0 * dot_ && near.y > 0.0 && near.y < 5.0 * dot_))) {
        float ink = 0.0;
        // REC, top left, beside its blinking dot.
        vec2 p = floor((fragCoord - vec2(m.x + 7.0 * dot_, iResolution.y - m.y - 5.0 * dot_)) / dot_);
        ink += glyph(p, 10) + glyph(p - vec2(4.0, 0.0), 11) + glyph(p - vec2(8.0, 0.0), 12);
        // CAM 01, top right.
        p = floor((fragCoord - vec2(iResolution.x - m.x - 23.0 * dot_, iResolution.y - m.y - 5.0 * dot_)) / dot_);
        ink += glyph(p, 12) + glyph(p - vec2(4.0, 0.0), 13) + glyph(p - vec2(8.0, 0.0), 14) + two(p - vec2(16.0, 0.0), 1);
        // Clock, bottom left: hours, minutes, seconds and hundredths.
        int secs = 23 * 3600 + 41 * 60 + int(iTime);
        p = floor((fragCoord - m) / dot_);
        ink += two(p, (secs / 3600) % 24) + two(p - vec2(10.0, 0.0), (secs / 60) % 60) + two(p - vec2(20.0, 0.0), secs % 60);
        ink += float(p.x == 8.0 || p.x == 18.0) * float(p.y == 1.0 || p.y == 3.0);
        ink += two(floor(near / dot_), int(extra.g * 99.0)) * step(0.5, extra.r);   // how much moves
        color = mix(color, mark, min(ink, 1.0));
    }
    color = hueTurn(color);
    if (mando4 > 0.04) {                                    // the recording lamp is red whatever the hue
        float blink = step(fract(iTime * 0.8), 0.6);
        float lamp = smoothstep(1.0, -1.0, length(fragCoord - vec2(m.x + 2.5 * dot_, iResolution.y - m.y - 2.5 * dot_)) - 2.6 * dot_);
        color = mix(color, vec3(1.0, 0.06, 0.03), lamp * blink);
    }
    fragColor = vec4(color * (0.35 + level), 1.0);
}
