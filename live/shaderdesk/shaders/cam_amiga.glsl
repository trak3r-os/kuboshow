// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Amiga
// Mando: 1 = Pixel size
// Mando: 2 = Shades
// Mando: 3 = Copper bars
// Mando: 4 = Ball size
// You, digitised by a home computer: 32 colours with ordered dithering, copper bars gliding behind,
// a red and white checkered ball bouncing across the screen and a snake of blocks at the bottom.
//! comun
vec2 screen() { return min(floor(vec2(320.0, 256.0) * exp2((0.5 - mando1) * 1.6)), iResolution.xy); }
//! pasada A
//! iChannel0 = camera
// The little screen, drawn at its own size in the lower left corner of the buffer.
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

float bayer(ivec2 p) {
    const int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[(p.y & 3) * 4 + (p.x & 3)]) + 0.5) / 16.0;
}

// Five hand-made colour ramps: grey, skin, red, blue, green.
vec3 ramp(int r, float t) {
    const vec3 lo[5] = vec3[5](vec3(0.07, 0.07, 0.13), vec3(0.22, 0.07, 0.07), vec3(0.25, 0.0, 0.07),
                               vec3(0.02, 0.02, 0.30), vec3(0.0, 0.14, 0.09));
    const vec3 md[5] = vec3[5](vec3(0.45, 0.45, 0.62), vec3(0.85, 0.47, 0.27), vec3(0.93, 0.13, 0.13),
                               vec3(0.13, 0.40, 0.93), vec3(0.15, 0.70, 0.27));
    const vec3 hi[5] = vec3[5](vec3(1.0), vec3(1.0, 0.93, 0.70), vec3(1.0, 0.75, 0.55),
                               vec3(0.70, 0.95, 1.0), vec3(0.85, 1.0, 0.55));
    return t < 0.5 ? mix(lo[r], md[r], t * 2.0) : mix(md[r], hi[r], t * 2.0 - 1.0);
}

vec3 digitise(vec3 c, float dither) {
    float y = lum(c);
    float cb = c.b - y + (dither - 0.5) * 0.04, cr = c.r - y + (dither - 0.5) * 0.04;
    int r = 0;
    if (cb * cb + cr * cr > 0.006) {
        if (cr > 0.0 && cb > -0.6 * cr) r = 2;
        else if (cr > 0.0) r = 1;
        else r = cb > 0.0 ? 3 : 4;
    }
    float steps = floor(mix(2.0, 8.0, mando2) + 0.5);
    float t = clamp((y - 0.47) * 1.3 + 0.55, 0.0, 1.0);
    t = clamp(floor(t * steps + dither) / steps, 0.0, 1.0);
    return floor(ramp(r, t) * 15.0 + 0.5) / 15.0;           // 12-bit colour
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float aspect = iResolution.x / iResolution.y;
    vec2 res = screen();
    vec2 vp = floor(fragCoord);
    fragColor = vec4(0.0, 0.0, 0.0, 1.0);
    if (vp.x >= res.x || vp.y >= res.y) return;
    vec2 uv = (vp + 0.5) / res;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float dither = bayer(ivec2(vp));
    bool cut = iCamera.y > 0.5 || iCamera.x < 0.01;
    float t = iTime;

    // Copper bars: each scanline has one colour.
    vec3 bars = vec3(0.0);
    for (int i = 0; i < 6; i++) {
        float fi = float(i);
        float y = 0.52 + 0.33 * sin(t * 0.9 + fi * 0.55) + 0.08 * sin(t * 1.7 + fi * 1.3);
        float h = 0.018 + 0.052 * mando3;
        float k = 1.0 - abs(uv.y - y) / h;
        if (k > 0.0) {
            vec3 tone = 0.5 + 0.5 * cos(vec3(0.0, 2.1, 4.2) + fi * 1.05 + 0.6);
            bars = tone * k * 1.35 + vec3(0.6) * max(k - 0.75, 0.0) * 2.0;
        }
    }
    bars = floor(min(bars, 1.0) * 15.0 + dither) / 15.0;
    bars *= smoothstep(0.0, 0.12, mando3) * (0.65 + 0.25 * iBand1);

    // A snake of blocks running a sine along the bottom.
    float col = floor(vp.x / 8.0);
    float sy = floor((0.085 + 0.045 * sin(col * 0.33 - t * 3.2) + 0.012 * sin(col * 0.11 + t * 1.3)) * res.y);
    float inBlock = step(mod(vp.x, 8.0), 5.5) * step(abs(vp.y - sy - 0.5), 4.5 + 4.0 * iBand2);
    if (inBlock > 0.0 && mando3 > 0.05) {
        vec3 tone = 0.5 + 0.5 * cos(vec3(0.0, 2.1, 4.2) + col * 0.21 - t);
        bars = floor(tone * (vp.y > sy + 1.0 ? 1.0 : 0.6) * 15.0 + 0.5) / 15.0;
    }

    // The bouncing ball, in picture heights.
    float rad = 0.34 * mando4 * (cut ? 1.0 : 0.62);
    float tri = abs(fract(t * 0.085) * 2.0 - 1.0);
    vec2 ctr = vec2(rad + (aspect - 2.0 * rad) * tri, rad + 0.14 + max(0.84 - 2.0 * rad, 0.0) * abs(sin(t * 1.75)));
    vec2 q = (p - ctr) / max(rad, 0.001);
    vec3 ball = vec3(0.0);
    float onBall = 0.0;
    if (rad > 0.04 && dot(q, q) < 1.0) {
        vec3 n = vec3(q, sqrt(1.0 - dot(q, q)));
        n.xy = mat2(0.955, 0.296, -0.296, 0.955) * n.xy;
        float spin = t * (fract(t * 0.085) < 0.5 ? 2.0 : -2.0);
        float lon = atan(n.x, n.z) + spin;
        float lat = asin(clamp(n.y, -1.0, 1.0));
        float check = mod(floor(lon * 2.5465) + floor(lat * 2.5465), 2.0);
        float light = clamp(dot(n, vec3(-0.45, 0.5, 0.74)), 0.0, 1.0);
        ball = mix(vec3(1.0, 0.93, 0.93), vec3(0.93, 0.06, 0.08), check) * (0.45 + 0.65 * light);
        ball = floor(min(ball, 1.0) * 7.0 + dither) / 7.0;
        onBall = 1.0;
    }

    vec3 color = bars;
    if (cut && dot((p - ctr - vec2(0.07, -0.02)) / max(rad, 0.001), (p - ctr - vec2(0.07, -0.02)) / max(rad, 0.001)) < 1.0)
        color *= 0.3;                                       // the ball's shadow on the bars
    if (onBall > 0.0) color = ball;

    vec4 c = camera(uv);
    if (cut) {
        if (c.a > 0.5) {
            color = digitise(c.rgb, dither);
        } else {
            vec2 o = 1.6 / res;
            float near = max(max(camera(uv + vec2(o.x, 0.0)).a, camera(uv - vec2(o.x, 0.0)).a),
                             max(camera(uv + vec2(0.0, o.y)).a, camera(uv - vec2(0.0, o.y)).a));
            if (near > 0.5) color = vec3(0.0);              // a black line lifts you off the bars
        }
    } else {
        // Whole picture: bars live in the overscan border, the ball flies in front.
        float border = max(step(uv.y, 0.14), step(0.92, uv.y));
        color = border > 0.0 ? bars : onBall > 0.0 ? ball : digitise(c.rgb, dither);
    }
    color *= mix(0.45, 1.0, iCamera.x);                     // no camera: the demo idles, dimmed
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
    vec3 color = texelFetch(iChannel0, ivec2(fragCoord / iResolution.xy * screen()), 0).rgb;
    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
