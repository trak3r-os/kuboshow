// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Sticker
// Mando: 1 = Halftone background
// Mando: 2 = Outline
// Mando: 3 = Wobble
// Mando: 4 = Gloss
// The person is a die-cut sticker with a thick white border and a drop shadow that tilts and bounces
// with the beat. Without a cut-out the whole picture becomes a sticker.
//! iChannel0 = camera

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}

vec3 halftone(vec2 p) {
    float t = iTime;
    vec2 r = mat2(0.866, 0.5, -0.5, 0.866) * p * 22.0 + vec2(t * 0.6, 0.0);
    vec2 cell = fract(r) - 0.5;
    float wave = 0.5 + 0.5 * sin(length(p - vec2(0.0, 0.5)) * 9.0 - t * 2.2);
    float fall = clamp(length((p - vec2(0.0, 0.5)) * vec2(0.8, 1.0)) * 1.15, 0.0, 1.0);
    float radius = 0.08 + 0.38 * fall * (0.55 + 0.45 * wave) + 0.08 * iBand1;
    float dot_ = smoothstep(radius + 0.06, radius - 0.06, length(cell));
    vec3 paint = mix(vec3(1.0, 0.05, 0.45), vec3(0.10, 0.25, 1.0), smoothstep(0.1, 0.9, p.y + 0.15 * sin(p.x * 2.0 + t * 0.4)));
    return paint * (dot_ * 0.72 + 0.07);
}

// The shape of a sticker without a cut-out: a rounded card, in picture coordinates.
float card(vec2 q, float aspect) {
    vec2 d = abs(vec2((q.x - 0.5) * aspect, q.y - 0.5)) - vec2(0.43 * aspect, 0.40) + 0.07;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - 0.07;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y);
    bool cut = iCamera.y > 0.5;
    vec3 col = hueShift(halftone(p)) * clamp(mando1 * 2.0 - 0.1, 0.0, 1.0) * (0.6 + 0.4 * iCamera.x);

    // The sticker sways, hops and swells on the beat (120 a minute when there is no music).
    float beat = iTime * 2.0;
    float kick = max(exp(-fract(beat) * 6.0), iOnset1);
    float move = mando3 * 2.0;
    float tilt = sin(beat * 1.5708) * 0.055 * move;
    float grow = (cut ? 0.90 : 0.93) * (1.0 + 0.030 * kick * move);
    vec2 middle = vec2(0.0, 0.47 + 0.012 * sin(fract(beat) * 3.14159) * move);
    mat2 turn = mat2(cos(tilt), -sin(tilt), sin(tilt), cos(tilt));
    vec2 q = turn * (p - middle) / grow + vec2(0.0, 0.47);
    vec2 s = vec2(q.x / aspect + 0.5, q.y);

    float width = 0.010 + 0.030 * mando2;
    vec2 shadowAt = turn * vec2(-0.035, 0.040);
    shadowAt.x /= aspect;

    vec4 c = camera(s);
    float inside, border, shadow;
    if (cut) {
        inside = smoothstep(0.3, 0.7, c.a);
        border = c.a;
        if (border < 0.99) {
            for (int i = 0; i < 8; i++) {                   // the white edge: the cut-out, made fatter
                float a = float(i) * 0.785398 + 0.2;
                border = max(border, camera(s + vec2(cos(a) / aspect, sin(a)) * width).a);
            }
        }
        border = smoothstep(0.25, 0.65, border);
        vec2 w = vec2(width * 0.6 / aspect, -width * 0.6);
        shadow = border < 0.99 ? max(camera(s + shadowAt + w).a, camera(s + shadowAt - w).a) : 0.0;
    } else {
        float d = card(s, aspect);
        inside = smoothstep(0.002, -0.002, d) * step(0.01, c.a);
        border = smoothstep(width + 0.002, width - 0.002, d) * iCamera.x;
        shadow = smoothstep(0.03, -0.01, card(s + shadowAt, aspect) - width) * iCamera.x;
    }

    col *= 1.0 - 0.82 * shadow;
    vec3 white = vec3(0.97, 0.97, 0.94);
    col = mix(col, white, border);
    vec3 print_ = clamp((c.rgb - 0.45) * 1.15 + 0.50, 0.0, 1.0);
    print_ = clamp(mix(vec3(luma(print_)), print_, 1.25), 0.0, 1.0);
    col = mix(col, print_, inside);

    // A band of light slides across the glossy paper every few seconds.
    float sweep = fract(iTime * 0.28) * 3.4 - 1.7;
    float band = q.x * 0.8 + (q.y - 0.5) * 0.6 - sweep;
    float shine = exp(-band * band * 90.0) + 0.6 * exp(-(band - 0.17) * (band - 0.17) * 700.0);
    col = mix(col, vec3(1.0), clamp(shine * mando4 * 0.75, 0.0, 0.7) * border);

    fragColor = vec4(col, 1.0);
}
