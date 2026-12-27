"""GLSL of the creatures: the bent sprites and the worlds behind them.

A world is painted once into two textures (back and front; the loops live there), and every frame only a light pass
reads them and adds what moves. Positions in the shaders are in heights of the canvas, x to the right, y down."""

# ----- creatures, sparks, window rims and the invitation: one program, instanced -----
SPRITE_VERTEX = """#version 300 es
precision highp float;
layout(location = 0) in vec2 aUv;       // of the mesh, y down
layout(location = 1) in vec4 aPlace;    // centre x, y; half size; angle (rims and card: half width, half height)
layout(location = 2) in vec4 aMove;     // cell, motion, phase, amplitude
layout(location = 3) in vec4 aPose;     // face (x scale), squash, depth, alpha
layout(location = 4) in vec4 aPaint;    // mode, then a colour or a strength
uniform float uAspect;
uniform vec2 uLight;                    // where the light of the world comes from, in canvas units
out vec2 vUv;
out vec2 vAt;                           // place on the canvas
out vec2 vSide;                         // the light, in the texture's own directions
flat out vec4 vMove;
flat out vec4 vPose;
flat out vec4 vPaint;

void main() {
    int mode = int(aPaint.x + 0.5);
    vec2 p = aUv - 0.5;
    float half_ = aPlace.z;
    vec2 at;
    vSide = vec2(0.0);
    if (mode <= 2) {
        int motion = int(aMove.y + 0.5);
        float ph = aMove.z, amp = aMove.w;
        float grow = mode == 0 ? 1.0 : 1.6;           // glows and shadows reach further than the drawing
        p *= grow;
        vec2 body = p + 0.5;                          // place on the drawing
        if (motion == 1) {                            // fish: a wave that runs to the tail
            float tail = pow(clamp(1.0 - body.x, 0.0, 1.0), 1.5);
            p.y += sin(ph - body.x * 5.6) * (0.012 + 0.13 * tail) * amp;
            p.x += tail * (1.0 - cos(ph - body.x * 5.6)) * 0.02 * amp;
        } else if (motion == 2) {                     // butterfly: the wings close over the body
            float out_ = abs(p.x) - 0.055;
            if (out_ > 0.0) {
                float fold = (0.5 - 0.5 * cos(ph)) * 1.3 * amp;
                p.x = sign(p.x) * (0.055 + out_ * cos(fold));
                p.y -= out_ * sin(fold) * 0.55;
            }
        } else if (motion == 3) {                     // bird: the wings beat, the body bobs
            float out_ = max(abs(p.x) - 0.16, 0.0);
            float s = sin(ph) * amp;
            p.y -= out_ * s * 1.25 + out_ * out_ * sin(ph - 1.3) * 1.9 * amp;
            p.x *= 1.0 - out_ * s * s * 0.45;
            p.y += s * 0.022;
        } else if (motion == 4) {                     // jellyfish: the bell closes, the arms trail
            float c = sin(ph) * amp;
            float low = smoothstep(0.45, 1.0, body.y);
            p.x *= 1.0 - 0.17 * c * (1.0 - low) - 0.05 * c * low;
            p.y += (1.0 - low) * 0.07 * c * (body.y - 0.3);
            p.x += sin(ph - body.y * 11.0) * 0.065 * low * amp;
        } else if (motion == 5) {                     // monster: arms and horns wobble
            float out_ = max(abs(p.x) - 0.27, 0.0);
            p.y += out_ * sin(ph + sign(p.x) * 1.5) * 0.7 * amp;
            p.x += sin(ph * 0.6) * max(0.0, -p.y - 0.2) * 0.12;
        } else if (motion == 7) {
            p.x += sin(ph + body.y * 6.0) * 0.02 * amp;
            p.y += sin(ph * 1.2 + body.x * 6.0) * 0.02 * amp;
        }
        float squash = aPose.y;
        p.y = (p.y - 0.4) * (1.0 - squash) + 0.4;     // squashed against its feet
        p.x *= 1.0 + squash * 0.8;
        float face = aPose.x;
        face = abs(face) < 0.07 ? 0.07 * (face < 0.0 ? -1.0 : 1.0) : face;
        p.x *= face;
        float c = cos(aPlace.w), s = sin(aPlace.w);
        at = aPlace.xy + mat2(c, s, -s, c) * (p * 2.0 * half_);
        vec2 light = mat2(c, -s, s, c) * uLight;
        vSide = vec2(light.x * sign(face), light.y);
        vUv = body;
    } else {
        vec2 half2 = (mode == 6 || mode == 8) ? aPlace.zw : vec2(half_);
        at = aPlace.xy + p * 2.0 * half2;
        vUv = aUv;
        if (mode == 6) vSide = half2;
    }
    vAt = at;
    vMove = aMove;
    vPose = aPose;
    vPaint = aPaint;
    gl_Position = vec4(at.x / uAspect * 2.0 - 1.0, 1.0 - at.y * 2.0, 0.0, 1.0);
}
"""

SPRITE_FRAGMENT = """#version 300 es
precision highp float;
in vec2 vUv;
in vec2 vAt;
in vec2 vSide;
flat in vec4 vMove;
flat in vec4 vPose;
flat in vec4 vPaint;
uniform sampler2D uAtlas;       // 8 x 5 cells, premultiplied
uniform sampler2D uGlow;        // their blurred copies
uniform sampler2D uCard;
uniform vec3 uAmbient;
uniform vec3 uRim;
uniform vec4 uFog;              // colour of the distance and how much of it the farthest take
uniform float uCaustic;
uniform float uTime;
out vec4 fragColor;             // premultiplied

const vec2 CELLS = vec2(8.0, 5.0);

void main() {
    int mode = int(vPaint.x + 0.5);
    if (mode <= 2) {
        float cell = vMove.x + 0.5;
        vec2 corner = vec2(floor(mod(cell, CELLS.x)), floor(cell / CELLS.x));
        if (any(lessThan(vUv, vec2(0.0))) || any(greaterThan(vUv, vec2(1.0)))) discard;
        vec2 st = (corner + clamp(vUv, 0.004, 0.996)) / CELLS;
        if (mode == 0) {
            vec4 t = texture(uAtlas, st);
            if (t.a < 0.004) discard;
            // the edge that looks at the light catches it: where a step towards the light leaves the drawing
            float beyond = texture(uAtlas, st + vSide * 0.035 / CELLS).a;
            vec3 c = t.rgb * uAmbient * (1.07 - 0.2 * vUv.y) + uRim * max(t.a - beyond, 0.0);
            if (uCaustic > 0.0) {
                float k = sin(vAt.x * 41.0 + sin(vAt.y * 33.0 + uTime * 1.4) * 2.0 + uTime)
                        * sin(vAt.y * 53.0 - vAt.x * 17.0 + uTime * 1.9);
                c += t.a * uCaustic * max(k, 0.0) * vec3(0.6, 1.0, 0.9) * (1.0 - vUv.y * 0.6);
            }
            c = mix(c, uFog.rgb * t.a, vPose.z * uFog.a);
            fragColor = vec4(c, t.a) * vPose.w;
        } else {
            vec4 g = texture(uGlow, st);
            if (g.a < 0.008) discard;
            if (mode == 1)      // adds light: its own colours, warmer white when it wants to be found
                fragColor = vec4((g.rgb * vPaint.y + vec3(1.0, 0.88, 0.55) * g.a * vPaint.z) * vPose.w, 0.005);
            else
                fragColor = vec4(0.0, 0.0, 0.0, min(g.a * 1.15, 1.0) * vPaint.y * vPose.w);
        }
        return;
    }
    vec2 p = vUv - 0.5;
    float a = vPose.w;
    if (mode == 3) {                // a soft dot
        float k = smoothstep(0.5, 0.05, length(p)) * a;
        fragColor = vec4(vPaint.yzw * k, k * 0.6);
    } else if (mode == 4) {         // a bubble
        float d = length(p) * 2.0;
        float ring = smoothstep(1.0, 0.86, d) * smoothstep(0.55, 0.95, d);
        float shine = smoothstep(0.24, 0.06, length(p - vec2(-0.16, -0.18)));
        float k = (ring * 0.8 + shine + 0.07 * step(d, 1.0)) * a;
        fragColor = vec4(vPaint.yzw * k, k * 0.6);
    } else if (mode == 5) {         // a four-pointed sparkle
        vec2 q = abs(p) * 2.0;
        float k = clamp(smoothstep(0.55, 0.0, sqrt(q.x) + sqrt(q.y) - 0.5) + smoothstep(0.34, 0.0, length(q)), 0.0, 1.0) * a;
        fragColor = vec4(mix(vPaint.yzw, vec3(1.0), k * 0.5) * k, k * 0.35);
    } else if (mode == 6) {         // the rim of a window: vSide is the quad's half size, the window is 0.035 inside it
        vec2 half_ = vSide, q = p * 2.0 * half_;
        vec2 inner = half_ - 0.035;
        float r = min(0.018, min(inner.x, inner.y));
        vec2 d = abs(q) - inner + r;
        float edge = length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r;
        float glow = exp(-abs(edge) * 190.0) * 0.8 + exp(-max(edge, 0.0) * 55.0) * step(0.0, edge) * 0.35;
        float run = 0.75 + 0.25 * sin(atan(q.y / half_.y, q.x / half_.x) * 3.0 - uTime * 1.3);
        float k = glow * run * a;
        fragColor = vec4(vPaint.yzw * k, k * 0.35);
    } else {                        // the invitation card
        fragColor = texture(uCard, vUv) * a;
    }
}
"""

# ----- the zones that are cut out of the projection stay dark -----
MASK_FRAGMENT = """#version 300 es
precision highp float;
uniform vec2 uRes;
uniform float uAspect;
uniform int uCount;
uniform vec2 uPoints[16];
uniform float uAlpha;
out vec4 fragColor;
void main() {
    vec2 p = vec2(gl_FragCoord.x / uRes.x * uAspect, 1.0 - gl_FragCoord.y / uRes.y);
    bool inside = false;
    vec2 a = uPoints[uCount - 1];
    for (int i = 0; i < uCount; i++) {
        vec2 b = uPoints[i];
        if ((a.y > p.y) != (b.y > p.y) && p.x < a.x + (b.x - a.x) * (p.y - a.y) / (b.y - a.y)) inside = !inside;
        a = b;
    }
    if (!inside) discard;
    fragColor = vec4(0.0, 0.0, 0.0, uAlpha);
}
"""

_HEAD = """#version 300 es
precision highp float;
precision highp int;
uniform vec2 uRes;
uniform float uAspect;
out vec4 fragColor;

float hash(vec2 p) {
    uvec2 q = uvec2(ivec2(p * 17.0 + 4096.0)) * uvec2(1597334677u, 3812015801u);
    uint h = (q.x ^ q.y) * 2246822519u;
    h ^= h >> 13u;
    return float(h >> 8u) / 16777216.0;
}
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
vec2 place() { return vec2(gl_FragCoord.x / uRes.x * uAspect, 1.0 - gl_FragCoord.y / uRes.y); }
float px;
float fill(float d) { return clamp(0.5 - d / px, 0.0, 1.0); }       // of a signed distance, antialiased
"""

# Back and front are premultiplied; in the night's back, alpha is how much a pixel twinkles.
_BAKE = {
    "aquarium": """
// a tapered, wavy blade of weed from its foot upwards
float weed(vec2 p, vec2 foot, float high, float wide, float bend, float turn) {
    float t = (foot.y - p.y) / high;
    if (t < 0.0 || t > 1.0) return 1.0;
    float x = foot.x + sin(t * 4.2 + turn) * bend * t + bend * 0.5 * t * t;
    return abs(p.x - x) - wide * (1.0 - t * t) * (0.8 + 0.2 * sin(t * 24.0 + turn));
}
vec3 back(vec2 p) {
    float y = p.y;
    vec3 c = mix(vec3(0.085, 0.55, 0.68), vec3(0.02, 0.21, 0.47), smoothstep(0.0, 0.5, y));
    c = mix(c, vec3(0.012, 0.075, 0.25), smoothstep(0.4, 0.92, y));
    c += vec3(0.3, 0.45, 0.36) * pow(max(0.0, 1.0 - y * 2.4), 2.0) * (0.45 + 0.75 * noise(vec2(p.x * 5.0, y * 9.0)));
    c *= 0.93 + 0.12 * noise(p * vec2(2.4, 3.3));
    // far rocks, two ridges fading into the water
    float ridge = 0.66 - 0.11 * noise(vec2(p.x * 3.1, 2.0)) - 0.05 * noise(vec2(p.x * 9.0, 5.0));
    c = mix(c, vec3(0.02, 0.17, 0.36), fill(ridge - y) * 0.75);
    ridge = 0.79 - 0.13 * noise(vec2(p.x * 2.2, 11.0)) - 0.04 * noise(vec2(p.x * 13.0, 3.0));
    c = mix(c, vec3(0.015, 0.11, 0.27), fill(ridge - y) * 0.9);
    // far weeds and corals
    for (int i = 0; i < 14; i++) {
        float h = hash(vec2(float(i), 3.0));
        float x = (float(i) + 0.3 + 0.6 * h) / 14.0 * uAspect;
        float d = weed(p, vec2(x, 0.9), 0.1 + 0.3 * hash(vec2(float(i), 9.0)), 0.008 + 0.006 * h, 0.03, h * 40.0);
        c = mix(c, mix(vec3(0.02, 0.24, 0.3), vec3(0.03, 0.18, 0.35), h), fill(d) * 0.85);
    }
    for (int i = 0; i < 26; i++) {
        float h = hash(vec2(float(i), 21.0)), k = hash(vec2(float(i), 22.0));
        vec2 at = vec2(hash(vec2(float(i), 23.0)) * uAspect, 0.845 + 0.03 * k);
        float d = length((p - at) * vec2(1.0, 1.25)) - 0.018 - 0.028 * h;
        d += 0.006 * sin(atan(p.y - at.y, p.x - at.x) * 9.0 + h * 9.0);
        vec3 coral = k < 0.33 ? vec3(0.45, 0.16, 0.36) : k < 0.66 ? vec3(0.16, 0.3, 0.45) : vec3(0.5, 0.27, 0.22);
        c = mix(c, coral * (0.55 + 0.45 * smoothstep(0.03, -0.02, p.y - at.y)), fill(d) * 0.9);
    }
    // sand
    float sand = 0.868 + 0.022 * sin(p.x * 5.3 + 1.0) + 0.011 * sin(p.x * 14.0);
    if (y > sand - px) {
        float deep = smoothstep(sand, 1.0, y);
        vec3 s = mix(vec3(0.5, 0.47, 0.4), vec3(0.22, 0.2, 0.25), deep);
        s *= 0.9 + 0.1 * sin(y * 190.0 + sin(p.x * 21.0) * 2.5 + noise(p * 40.0) * 3.0);
        s += (noise(p * 150.0) - 0.5) * 0.13 + smoothstep(0.78, 0.92, noise(p * 75.0 + 7.0)) * 0.12;
        s = mix(s, vec3(0.02, 0.2, 0.4), 0.28 * (1.0 - deep));
        c = mix(c, s, fill(sand - y));
    }
    // pebbles and a star
    for (int i = 0; i < 18; i++) {
        float h = hash(vec2(float(i), 31.0));
        vec2 at = vec2(hash(vec2(float(i), 32.0)) * uAspect, 0.91 + 0.08 * hash(vec2(float(i), 33.0)));
        float d = length((p - at) * vec2(1.0, 1.7)) - 0.006 - 0.016 * h;
        vec3 stone = mix(vec3(0.2, 0.25, 0.34), vec3(0.45, 0.35, 0.33), h);
        c = mix(c, stone * (1.25 - smoothstep(-0.02, 0.02, p.y - at.y) * 0.6), fill(d));
    }
    vec2 q = p - vec2(uAspect * 0.62, 0.945);
    float a = atan(q.y, q.x);
    float star = length(q * vec2(1.0, 1.35)) - 0.012 - 0.02 * pow(0.5 + 0.5 * cos(a * 5.0 + 1.0), 3.0);
    c = mix(c, vec3(0.92, 0.42, 0.25) * (1.0 + 0.3 * step(0.75, hash(floor(q * 300.0)))), fill(star));
    return c;
}
vec4 front(vec2 p) {
    vec4 o = vec4(0.0);
    for (int i = 0; i < 15; i++) {
        float h = hash(vec2(float(i), 51.0)), k = hash(vec2(float(i), 52.0));
        // thick at both sides, a few low ones between
        float side = i < 5 ? 0.01 + 0.035 * float(i) : i < 10 ? uAspect - 0.01 - 0.038 * float(i - 5)
                   : (0.2 + 0.15 * float(i - 10)) * uAspect;
        float high = i < 10 ? 0.16 + 0.26 * h : 0.05 + 0.07 * h;
        float d = weed(p, vec2(side, 1.02), high, 0.011 + 0.01 * k, 0.035, h * 30.0);
        vec3 c = k < 0.4 ? vec3(0.07, 0.5, 0.35) : k < 0.75 ? vec3(0.2, 0.62, 0.3) : vec3(0.62, 0.22, 0.42);
        c *= 0.45 + 0.75 * smoothstep(1.0, 1.0 - high, p.y);
        float a = fill(d);
        o = vec4(c, 1.0) * a + o * (1.0 - a);
    }
    for (int i = 0; i < 6; i++) {          // boulders in the corners
        float h = hash(vec2(float(i), 61.0));
        float x = i < 3 ? -0.02 + 0.08 * float(i) : uAspect + 0.02 - 0.085 * float(i - 3);
        vec2 at = vec2(x, 1.01 - 0.015 * h);
        float d = length((p - at) * vec2(1.0, 1.35)) - 0.05 - 0.05 * h + 0.012 * noise(p * 28.0);
        vec3 c = mix(vec3(0.06, 0.09, 0.2), vec3(0.19, 0.2, 0.36), smoothstep(0.05, -0.09, p.y - at.y));
        c += 0.09 * smoothstep(0.55, 0.9, noise(p * 55.0));
        float a = fill(d);
        o = vec4(c, 1.0) * a + o * (1.0 - a);
    }
    return o;
}
""",
    "night": """
vec4 sky(vec2 p) {
    float y = p.y, twinkle = 0.0;
    vec3 c = mix(vec3(0.012, 0.016, 0.075), vec3(0.07, 0.05, 0.22), smoothstep(0.0, 0.5, y));
    c = mix(c, vec3(0.27, 0.12, 0.33), smoothstep(0.42, 0.75, y));
    c = mix(c, vec3(0.62, 0.31, 0.33), smoothstep(0.66, 0.95, y));
    // the milky way
    float way = exp(-pow((y - 0.2 - 0.16 * sin(p.x * 1.7)) * 6.0, 2.0));
    c += vec3(0.09, 0.08, 0.17) * way * (0.3 + noise(p * 14.0) + 0.6 * noise(p * 37.0));
    for (int layer = 0; layer < 2; layer++) {
        float n = layer == 0 ? 26.0 : 60.0;
        vec2 g = p * n, i = floor(g);
        float h = hash(i + float(layer) * 91.0);
        if (h > (layer == 0 ? 0.82 : 0.86 - way * 0.2) && y < 0.7) {
            vec2 at = i + 0.25 + 0.5 * vec2(hash(i + 3.0), hash(i + 5.0));
            float d = length(g - at) / n;
            float k = fill(d - (layer == 0 ? 0.0016 + 0.0022 * hash(i + 9.0) : 0.0008))
                    + 0.0000035 / (d * d + 0.00001) * float(1 - layer) * smoothstep(0.25, 0.05, length(g - at));
            vec3 tint = mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.9, 0.7), hash(i + 7.0));
            c += tint * k * (1.0 - smoothstep(0.4, 0.7, y)) * (layer == 0 ? 1.0 : 0.55);
            twinkle = max(twinkle, clamp(k, 0.0, 1.0));
        }
    }
    vec2 moon = vec2(uAspect * 0.81, 0.19);
    float d = length(p - moon);
    c += vec3(0.5, 0.52, 0.7) * exp(-d * 11.0) * 0.55;
    vec3 face = vec3(1.0, 0.96, 0.84) * (0.9 + 0.14 * smoothstep(0.35, 0.75, noise(p * 46.0)))
              - vec3(0.1, 0.1, 0.07) * smoothstep(0.55, 0.75, noise(p * 27.0 + 3.0));
    c = mix(c, face, fill(d - 0.075));
    return vec4(c, twinkle);
}
// a row of buildings `wide` each, roofs between high and low
vec4 row(vec2 p, vec4 behind, float wide, float high, float low, vec3 wall, float seed, float lit) {
    float n = floor(p.x / wide), x = fract(p.x / wide) * wide;
    float h = hash(vec2(n, seed)), top = mix(high, low, h);
    float mast = (h > 0.7 ? abs(x - wide * 0.5) - 0.0022 : 1.0);
    bool tower = mast < 0.0 && p.y > top - 0.05;
    if (p.y < top && !tower) return behind;
    vec3 c = wall * (0.85 + 0.3 * hash(vec2(n, seed + 1.0))) * (1.0 - 0.25 * smoothstep(top, top + 0.25, p.y));
    c += vec3(0.25, 0.16, 0.3) * fill(abs(p.y - top) - 0.003);
    float twinkle = 0.0;
    vec2 size = vec2(wide / floor(2.0 + 3.0 * hash(vec2(n, seed + 2.0))), 0.024);
    vec2 g = vec2(x, p.y - top - 0.008) / size, i = floor(g), f = fract(g);
    float w = hash(i + vec2(n * 7.0, seed * 3.0));
    if (p.y > top + 0.008 && w < lit && abs(f.x - 0.5) < 0.27 && abs(f.y - 0.5) < 0.29) {
        c = mix(vec3(1.0, 0.78, 0.36), vec3(0.55, 0.85, 1.0), step(0.78, hash(i + n + 5.0))) * (0.55 + 0.45 * hash(i + n));
        twinkle = step(w, lit * 0.25);
    }
    if (tower && p.y < top && p.y < top - 0.043) return vec4(1.0, 0.25, 0.25, 1.0);
    return vec4(c, twinkle);
}
vec4 back4(vec2 p) {
    vec4 c = sky(p);
    c = row(p, c, 0.047, 0.62, 0.82, vec3(0.17, 0.11, 0.3), 4.0, 0.22);
    c = row(p + vec2(0.03, 0.0), c, 0.083, 0.7, 0.9, vec3(0.085, 0.065, 0.19), 8.0, 0.3);
    return c;
}
vec4 front(vec2 p) {
    vec4 o = row(p, vec4(0.0), 0.14, 0.89, 0.975, vec3(0.03, 0.028, 0.085), 15.0, 0.12);
    float a = step(p.y, 0.999) * (o.rgb == vec3(0.0) ? 0.0 : 1.0);
    return vec4(o.rgb * a, a);
}
""",
    "jungle": """
// signed distance of a pointed leaf of half length r and half width w, turned by a
float leaf(vec2 q, float a, float r, float w, out float vein) {
    float c = cos(a), s = sin(a);
    q = vec2(c * q.x + s * q.y, -s * q.x + c * q.y);
    float t = clamp(q.x / r, -1.0, 1.0);
    vein = q.y / max(w, 0.001);
    float half_ = w * (1.0 - t * t) * (1.0 - 0.18 * t);
    return max(abs(q.y) - half_, abs(q.x) - r);
}
vec3 foliage(vec2 p, vec3 c, float n, vec3 tint, float chance, float low, float seed, float haze) {
    vec2 g = p * n, i = floor(g);
    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
        vec2 j = i + vec2(float(dx), float(dy));
        float h = hash(j + seed);
        // thick at the top, at the sides and near the ground, open in the middle where the creatures play
        vec2 centre = (j + 0.5) / n;
        float side = abs(centre.x / uAspect - 0.5) * 2.0;
        float want = chance * max(max(1.0 - centre.y * 3.2, side * side * 0.95), smoothstep(low, 1.0, centre.y));
        if (h > want) continue;
        vec2 at = j + vec2(hash(j + seed + 1.0), hash(j + seed + 2.0));
        float vein, d = leaf((g - at) / n, hash(j + seed + 3.0) * 6.283, (0.75 + 0.5 * hash(j + seed + 4.0)) / n,
                             (0.28 + 0.2 * hash(j + seed + 5.0)) / n, vein);
        vec3 col = tint * (0.7 + 0.65 * hash(j + seed + 6.0)) * (1.0 + 0.22 * sign(vein) - 0.12 * abs(vein));
        col = mix(col, col * 1.6 + vec3(0.02, 0.05, 0.0), fill(abs(vein) - 0.07) * 0.7);
        col = mix(col, vec3(0.13, 0.38, 0.3), haze);
        c = mix(c, col * 0.62, fill(d - 0.004) * 0.55);      // its shade on what is behind
        c = mix(c, col, fill(d));
    }
    return c;
}
vec3 back(vec2 p) {
    float y = p.y;
    vec3 c = mix(vec3(0.24, 0.52, 0.36), vec3(0.045, 0.25, 0.22), smoothstep(0.0, 0.55, y));
    c = mix(c, vec3(0.015, 0.1, 0.1), smoothstep(0.5, 1.0, y));
    c += vec3(0.55, 0.55, 0.22) * exp(-length((p - vec2(uAspect * 0.72, -0.05)) * vec2(0.8, 1.0)) * 3.2) * 0.7;
    c *= 0.85 + 0.3 * noise(p * 6.0);
    for (int i = 0; i < 7; i++) {       // far trunks
        float h = hash(vec2(float(i), 71.0));
        float x = (float(i) + h) / 7.0 * uAspect + 0.035 * sin(y * 4.0 + h * 9.0);
        float d = abs(p.x - x) - (0.008 + 0.022 * h) * (0.7 + 0.4 * y);
        c = mix(c, mix(vec3(0.05, 0.2, 0.18), vec3(0.09, 0.27, 0.22), h), fill(d) * 0.8);
    }
    c = foliage(p, c, 15.0, vec3(0.09, 0.34, 0.24), 1.05, 0.55, 100.0, 0.38);
    c = foliage(p, c, 9.0, vec3(0.06, 0.3, 0.17), 0.95, 0.66, 200.0, 0.12);
    // mossy ground with flowers
    float ground = 0.895 + 0.02 * sin(p.x * 6.1) + 0.012 * noise(vec2(p.x * 23.0, 1.0));
    vec3 moss = mix(vec3(0.19, 0.36, 0.1), vec3(0.05, 0.1, 0.07), smoothstep(ground, 1.0, y));
    moss *= 0.75 + 0.5 * noise(p * 60.0);
    c = mix(c, moss, fill(ground - y));
    for (int i = 0; i < 34; i++) {
        float h = hash(vec2(float(i), 81.0));
        vec2 at = vec2(hash(vec2(float(i), 82.0)) * uAspect, 0.9 + 0.085 * hash(vec2(float(i), 83.0)));
        vec2 q = p - at;
        float d = length(q) - (0.005 + 0.007 * h) * (0.75 + 0.35 * cos(atan(q.y, q.x) * 5.0 + h * 9.0));
        vec3 petal = h < 0.35 ? vec3(1.0, 0.42, 0.6) : h < 0.7 ? vec3(1.0, 0.8, 0.25) : vec3(0.75, 0.6, 1.0);
        c = mix(c, petal, fill(d));
        c = mix(c, vec3(1.0, 0.95, 0.6), fill(length(q) - 0.0028));
    }
    return c;
}
void over(inout vec4 o, vec3 c, float a) { o = vec4(c, 1.0) * a + o * (1.0 - a); }
void big(inout vec4 o, vec2 p, vec2 foot, float a, float r, vec3 tint) {
    vec2 mid = foot + vec2(cos(a), sin(a)) * r;
    float vein, d = leaf(p - mid, a, r, r * 0.36, vein);
    float t = dot(p - foot, vec2(cos(a), sin(a))) / (2.0 * r);
    vec3 col = tint * (0.55 + 0.75 * t) * (1.0 + 0.2 * sign(vein));
    float ribs = abs(fract((t - abs(vein) * 0.17) * 9.0) - 0.5);
    col *= 1.0 - 0.2 * step(ribs, 0.1) * step(0.08, abs(vein));
    col = mix(col, tint * 2.1, fill(abs(vein) - 0.035));
    over(o, col, fill(d));
}
vec4 front(vec2 p) {
    vec4 o = vec4(0.0);
    vec3 a = vec3(0.04, 0.27, 0.15), b = vec3(0.09, 0.38, 0.14), k = vec3(0.025, 0.17, 0.14);
    float w = uAspect;
    big(o, p, vec2(-0.04, 1.05), -1.95, 0.17, k);
    big(o, p, vec2(-0.04, 1.03), -0.95, 0.2, a);
    big(o, p, vec2(-0.02, 1.04), -0.38, 0.16, b);
    big(o, p, vec2(w + 0.04, 1.05), -1.15, 0.18, k);
    big(o, p, vec2(w + 0.04, 1.02), -2.2, 0.2, a);
    big(o, p, vec2(w + 0.02, 1.05), -2.78, 0.16, b);
    big(o, p, vec2(w * 0.36, 1.06), -1.9, 0.07, a);
    big(o, p, vec2(w * 0.37, 1.06), -1.05, 0.06, k);
    big(o, p, vec2(-0.03, -0.03), 0.55, 0.13, k);
    big(o, p, vec2(w + 0.03, -0.03), 2.5, 0.15, k);
    for (int i = 0; i < 6; i++) {       // vines with little leaves
        float h = hash(vec2(float(i), 91.0));
        float x = i < 3 ? (0.02 + 0.07 * float(i) + 0.02 * h) : w - 0.02 - 0.08 * float(i - 3) - 0.02 * h;
        float len = 0.14 + 0.2 * hash(vec2(float(i), 92.0));
        float vx = x + 0.018 * sin(p.y * 17.0 + h * 20.0);
        if (p.y < len) over(o, vec3(0.05, 0.2, 0.1), fill(abs(p.x - vx) - 0.0026));
        float cell = floor(p.y / 0.035);
        for (int n = -1; n <= 1; n++) {
            float at = (cell + float(n) + 0.5) * 0.035;
            if (at > len || at < 0.0) continue;
            float side = mod(cell + float(n), 2.0) < 1.0 ? 1.0 : -1.0;
            vec2 foot = vec2(x + 0.018 * sin(at * 17.0 + h * 20.0), at);
            float vein, d = leaf(p - foot - vec2(side * 0.017, 0.006), side * 0.35, 0.02, 0.009, vein);
            over(o, b * (0.8 + 0.5 * hash(vec2(at * 90.0, h))) * (1.0 + 0.2 * sign(vein)), fill(d));
        }
    }
    return o;
}
""",
}

_BAKE_MAIN = {
    "aquarium": "fragColor = uFront ? front(p) : vec4(back(p), 1.0);",
    "night": "fragColor = uFront ? front(p) : back4(p);",
    "jungle": "fragColor = uFront ? front(p) : vec4(back(p), 1.0);",
}


def bake_source(world):
    return (_HEAD + "uniform bool uFront;\n" + _BAKE[world]
            + "void main() {\n    vec2 p = place();\n    px = 1.3 / uRes.y;\n    " + _BAKE_MAIN[world] + "\n}\n")


_LIVE_HEAD = _HEAD + """
uniform sampler2D uBack;
uniform float uTime;
vec4 painted(vec2 offset) { return texture(uBack, gl_FragCoord.xy / uRes + offset); }
"""

_LIVE = {
    "aquarium": """
void main() {
    vec2 p = place();
    px = 1.3 / uRes.y;
    float t = uTime;
    vec3 c = painted(vec2(sin(p.y * 37.0 + t * 1.5) * 0.0016, sin(p.x * 23.0 + t * 1.1) * 0.0012)).rgb;
    float s = p.x + p.y * 0.34;                                   // rays from the surface
    float ray = max(sin(s * 9.0 + t * 0.31) + sin(s * 21.0 - t * 0.23) - 0.55, 0.0);
    float depth = max(1.0 - p.y * 1.18, 0.0);
    c += vec3(0.16, 0.42, 0.4) * ray * depth * depth * 0.62;
    if (p.y > 0.8) {                                              // light dancing on the sand
        float k = sin(p.x * 34.0 + sin(p.y * 61.0 + t * 1.3) * 2.2 + t) * sin(p.y * 90.0 - p.x * 19.0 + t * 1.7);
        c += vec3(0.3, 0.55, 0.45) * max(k, 0.0) * smoothstep(0.8, 0.9, p.y) * 0.3;
    }
    float col = floor(p.x / 0.115), h = hash(vec2(col, 5.0));     // streams of bubbles
    if (h > 0.45) {
        float speed = 0.07 + 0.08 * h, gap = 0.34 + 0.4 * hash(vec2(col, 6.0));
        float up = p.y + t * speed + h * 9.0;
        float n = floor(up / gap);
        float dy = (fract(up / gap) - 0.5) * gap;
        float r = 0.0045 + 0.008 * hash(vec2(col, n));
        float x = (col + 0.3 + 0.4 * hash(vec2(n, col))) * 0.115 + sin(t * 2.3 + n * 3.0 + p.y * 11.0) * 0.008;
        float d = length(vec2(p.x - x, dy));
        float ring = fill(d - r) * smoothstep(r * 0.4, r, d);
        float shine = fill(length(vec2(p.x - x + r * 0.35, dy + r * 0.35)) - r * 0.24);
        c += vec3(0.55, 0.85, 0.95) * (ring * 0.55 + shine * 0.8) * smoothstep(0.92, 0.82, p.y);
    }
    vec2 g = p * 19.0 + vec2(sin(t * 0.2) * 0.6, t * 0.12);       // specks adrift
    vec2 i = floor(g);
    float k = hash(i);
    if (k > 0.72) {
        vec2 at = 0.2 + 0.6 * vec2(hash(i + 1.0), hash(i + 2.0)) + 0.12 * vec2(sin(t + k * 40.0), cos(t * 0.8 + k * 30.0));
        c += vec3(0.4, 0.7, 0.75) * fill((length(fract(g) - at) - 0.03 - 0.03 * k) / 19.0) * 0.45;
    }
    fragColor = vec4(c, 1.0);
}
""",
    "night": """
void main() {
    vec2 p = place();
    px = 1.3 / uRes.y;
    float t = uTime;
    vec4 b = painted(vec2(0.0));
    float h = hash(floor(p * 26.0));                               // a star, or a window, at its own pace
    vec3 c = b.rgb * (1.0 + b.a * 0.5 * sin(t * (0.8 + 2.4 * h) + h * 40.0));
    float haze = sin(p.x * 2.3 + t * 0.06) * sin(p.y * 13.0 - p.x * 1.9 + t * 0.03) - 0.35;
    c += vec3(0.09, 0.05, 0.13) * max(haze, 0.0) * smoothstep(0.75, 0.3, p.y);
    float turn = floor(t / 7.0), age = fract(t / 7.0) * 7.0;       // a shooting star now and then
    if (age < 1.1 && p.y < 0.55) {
        vec2 from = vec2((0.15 + 0.6 * hash(vec2(turn, 1.0))) * uAspect, 0.05 + 0.2 * hash(vec2(turn, 2.0)));
        vec2 way = normalize(vec2(hash(vec2(turn, 3.0)) > 0.5 ? 1.0 : -1.0, 0.45));
        vec2 head = from + way * age * 0.55, q = p - head;
        float along = clamp(-dot(q, way), 0.0, 0.14);
        float d = length(q + way * along);
        c += vec3(0.85, 0.9, 1.0) * fill(d - 0.0022 * (1.0 - along / 0.14)) * (1.0 - along / 0.14) * (1.0 - age / 1.1);
    }
    fragColor = vec4(c, 1.0);
}
""",
    "jungle": """
void main() {
    vec2 p = place();
    px = 1.3 / uRes.y;
    float t = uTime;
    vec3 c = painted(vec2(sin(t * 0.7 + p.y * 9.0 + p.x * 4.0) * 0.0018 * (1.0 - p.y), 0.0)).rgb;
    float s = p.x * 0.9 + p.y * 0.45;                             // shafts of sun
    float ray = max(sin(s * 11.0 + t * 0.21) + sin(s * 26.0 - t * 0.17) - 0.7, 0.0);
    c += vec3(0.38, 0.4, 0.17) * ray * max(1.0 - p.y * 1.25, 0.0) * 0.55;
    vec2 g = p / 0.17, i = floor(g);                              // fireflies
    float h = hash(i + 40.0);
    if (h > 0.6) {
        vec2 at = i + 0.5 + 0.32 * vec2(sin(t * (0.3 + 0.4 * h) + h * 20.0), cos(t * (0.45 + 0.3 * h) + h * 31.0));
        float d = length(g - at) * 0.17;
        float on = 0.55 + 0.45 * sin(t * 1.7 + h * 50.0);
        c += vec3(1.0, 0.95, 0.45) * on * (fill(d - 0.0035) + 0.000045 / (d * d + 0.00006) * smoothstep(0.08, 0.02, d));
    }
    fragColor = vec4(c, 1.0);
}
""",
}


def live_source(world):
    return _LIVE_HEAD + _LIVE[world]


# The front layer (weeds, roofs, big leaves), over the creatures: it sways, more the further from its root.
FRONT_FRAGMENT = """#version 300 es
precision highp float;
uniform sampler2D uFrontTex;
uniform vec2 uRes;
uniform float uTime;
uniform float uSway;
uniform float uAlpha;
out vec4 fragColor;
void main() {
    vec2 uv = gl_FragCoord.xy / uRes;
    float y = 1.0 - uv.y;
    float amp = y > 0.5 ? smoothstep(1.0, 0.68, y) : smoothstep(0.0, 0.3, y);
    uv.x += sin(uTime * 1.2 + uv.x * 11.0 + y * 7.0) * uSway * amp;
    vec4 c = texture(uFrontTex, uv);
    if (c.a < 0.004) discard;
    fragColor = c * uAlpha;
}
"""
