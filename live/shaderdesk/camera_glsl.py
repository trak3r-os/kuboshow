"""GLSL of the camera: the passes that prepare its picture (camera_gl.py) and what a shader gets to read it.

A shader declares the channels it wants, all of them optional:

    //! iChannel0 = camera              the picture; alpha is the cut-out (1 = person), or 1 everywhere without one
    //! iChannel1 = camera:flow         where things move
    //! iChannel2 = camera:past         the last seconds of the picture
    //! iChannel3 = camera:plate        the learnt empty background

and gets these functions, whose `uv` is always 0..1 over the shader's own picture, y upwards. The camera fills the
picture (cropped, never stretched) and follows the Size and Position controls of the scene (cam_zoom, cam_x, cam_y).
Outside the camera's picture, and when there is no camera, everything is 0.

    vec4  camera(vec2 uv)                 colour and cut-out
    vec2  cameraFlow(vec2 uv)             movement there, in uv units per second
    float cameraMotion(vec2 uv)           0..1, how much moves there; fades in about half a second
    float cameraSoft(vec2 uv)             the cut-out, very blurred: a cheap glow. Without a cut-out, where things move
    vec4  cameraPast(vec2 uv, float age)  colour and cut-out as they were; age 0 = now .. 1 = about 2.5 s ago
    vec3  cameraPlate(vec2 uv)            the background without anybody; if none was learnt, the picture itself
    vec2  cameraTexel()                   one camera pixel in uv units, for edges and blurs
    iCamera                               x presence 0..1 (fades when it is unplugged), y 1 with a cut-out,
                                          z how much moves in all the picture 0..1, w its width / height
    iCameraClock.z                        1 when there is a learnt background, 0 when cameraPlate is only the picture
"""

HEAD = """#version 300 es
precision highp float;
precision highp sampler2D;
uniform vec2 size;              // of the target, in pixels
out vec4 result;
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec2 chroma(vec3 c) { float y = luma(c); return vec2((c.b - y) * 0.564, (c.r - y) * 0.713); }
vec2 tint(vec3 c) { return chroma(c) / max(luma(c), 0.12); }        // the colour whatever its brightness
uniform vec3 grade;             // brightness, contrast, saturation
vec3 graded(vec3 c) {
    c = (c - 0.5) * grade.y + 0.5 + grade.x;
    return clamp(mix(vec3(luma(c)), c, grade.z), 0.0, 1.0);
}
"""

# ---------- where the picture comes from ----------
FROM_CAMERA = """
uniform sampler2D planeY, planeU, planeV;
vec3 rgb(float y, vec2 c) {
    return vec3(y + 1.402 * c.y, y - 0.344136 * c.x - 0.714136 * c.y, y + 1.772 * c.x);
}
vec3 source(vec2 uv, out vec3 calm) {           // calm: with less colour noise, to compare it
    uv.y = 1.0 - uv.y;                          // the first row of a frame is the top one
    float y = texture(planeY, uv).r;
    vec2 c = vec2(texture(planeU, uv).r, texture(planeV, uv).r) - 0.501961;
    vec2 d = 1.5 / vec2(textureSize(planeU, 0));
    vec2 n = vec2(texture(planeU, uv + d).r, texture(planeV, uv + d).r)
           + vec2(texture(planeU, uv - d).r, texture(planeV, uv - d).r)
           + vec2(texture(planeU, uv + vec2(d.x, -d.y)).r, texture(planeV, uv + vec2(d.x, -d.y)).r)
           + vec2(texture(planeU, uv + vec2(-d.x, d.y)).r, texture(planeV, uv + vec2(-d.x, d.y)).r);
    calm = rgb(y, (c + n - 4.0 * 0.501961) * 0.2);
    return rgb(y, c);
}
"""

# A person dancing in front of a green cloth (or in a room when no colour is keyed), to rehearse without a camera.
FROM_PRACTICE = """
uniform float time;
uniform float aspect;
uniform bool room;
uniform bool empty;
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
// Distances come as (distance, the way out of the shape): without derivatives a part can be skipped where it is not.
vec3 disc(vec2 p, vec2 squash, float r) {
    p *= squash;
    float l = length(p);
    return vec3(l - r, p / max(l, 1e-5));
}
vec3 limb(vec2 p, vec2 a, vec2 b, float ra, float rb) {
    vec2 pa = p - a, ba = b - a;
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    return disc(pa - ba * h, vec2(1.0), mix(ra, rb, h));
}
void part(inout vec3 col, vec3 shape, vec3 paint, float width) {
    float d = shape.x, edge = 1.3 / size.y;
    if (d > edge) return;
    vec2 g = shape.yz;
    float round_ = clamp(1.0 + d / width, 0.0, 1.0);        // 0 in the middle, 1 at the rim
    float light = 0.86 + 0.34 * dot(g, vec2(0.6, 0.8)) * round_ - 0.16 * round_ * round_;
    col = mix(col, paint * light, smoothstep(edge, -edge, d));
}
vec3 backdrop(vec2 uv, vec2 p) {
    if (!room) {
        float folds = 0.05 * sin(p.x * 21.0 + sin(p.y * 3.0) * 1.4) + 0.03 * sin(p.x * 47.0 + p.y * 2.0);
        vec3 cloth = vec3(0.10, 0.62, 0.20) * (0.92 + folds + 0.22 * exp(-dot(p - vec2(0.1, 0.7), p - vec2(0.1, 0.7)) * 3.0));
        return cloth * (0.78 + 0.22 * smoothstep(0.0, 0.25, uv.y)) * (1.0 - 0.25 * length(uv - 0.5));
    }
    vec3 wall = mix(vec3(0.33, 0.40, 0.34), vec3(0.55, 0.64, 0.55), uv.y) * (1.05 - 0.4 * length(uv - vec2(0.35, 0.7)));
    vec2 w = abs(p - vec2(-0.52, 0.70)) - vec2(0.17, 0.19);                 // a window
    float frame = max(w.x, w.y);
    vec3 sky = mix(vec3(0.95, 0.80, 0.62), vec3(0.42, 0.62, 0.88), smoothstep(0.52, 0.88, p.y));
    vec2 bars = abs(p - vec2(-0.52, 0.70));
    vec3 pane = min(bars.x, bars.y) < 0.008 ? vec3(0.92) : sky;
    wall = frame < 0.0 ? pane : frame < 0.022 ? vec3(0.93, 0.91, 0.87) : wall;
    vec2 q = abs(p - vec2(0.60, 0.68)) - vec2(0.13, 0.16);                  // a picture
    float pic = max(q.x, q.y);
    if (pic < 0.015) wall = pic > 0.0 ? vec3(0.12) : mix(vec3(0.85, 0.25, 0.20), vec3(0.15, 0.35, 0.60), step(length(p - vec2(0.60, 0.66)), 0.08));
    vec3 floor_ = vec3(0.34, 0.20, 0.12) * (0.85 + 0.2 * step(0.5, fract((p.x) / (0.12 + (0.16 - p.y) * 0.9))));
    return p.y < 0.13 ? floor_ : p.y < 0.155 ? vec3(0.85, 0.82, 0.78) : wall;
}
vec3 source(vec2 uv, out vec3 calm) {
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y);
    vec3 col = backdrop(uv, p);
    if (!empty && abs(p.x - sin(time * 0.55) * 0.20) < 0.50) {          // nobody is further out than that
        float beat = time * 5.2;
        float hop = abs(sin(beat * 0.5)) * 0.022;
        float sway = sin(beat * 0.5) * 0.035;
        vec2 hips = vec2(sin(time * 0.55) * 0.20 + sway, 0.375 + hop);
        vec2 chest = hips + vec2(-sway * 0.7, 0.215);
        vec2 neck = chest + vec2(sway * 0.2, 0.085);
        vec2 head = neck + vec2(sin(beat * 0.5 + 0.6) * 0.016, 0.092);
        const vec3 skin = vec3(0.86, 0.62, 0.48), jeans = vec3(0.16, 0.22, 0.42), hair = vec3(0.17, 0.09, 0.07);
        // legs
        if (p.y < hips.y + 0.06) for (int i = 0; i < 2; i++) {
            float s = i == 0 ? -1.0 : 1.0;
            vec2 foot = vec2(hips.x * 0.75 + s * 0.088 - sway * 0.3, 0.035 + max(0.0, sin(beat * 0.5 + s * 1.57)) * 0.030);
            vec2 hip = hips + vec2(s * 0.040, -0.01);
            vec2 knee = (hip + foot) * 0.5 + vec2(s * 0.030 + 0.012 * sin(beat * 0.5), 0.012);
            part(col, limb(p, foot, foot + vec2(s * 0.040, -0.006), 0.022, 0.018), vec3(0.92, 0.92, 0.95), 0.022);
            part(col, limb(p, knee, foot + vec2(0.0, 0.025), 0.036, 0.026), jeans, 0.034);
            part(col, limb(p, hip, knee, 0.050, 0.038), jeans, 0.045);
        }
        part(col, limb(p, hips + vec2(-0.028, 0.0), hips + vec2(0.028, 0.0), 0.055, 0.055), jeans, 0.05);
        // arms: one waves high, the other swings, and they change over
        vec2 elbow[2], hand[2], shoulder[2];
        for (int i = 0; i < 2; i++) {
            float s = i == 0 ? -1.0 : 1.0;
            shoulder[i] = chest + vec2(s * 0.082, 0.040);
            float high = 0.5 + 0.5 * sin(time * 0.8 + (i == 0 ? 0.0 : 2.2));
            float a = mix(-1.15, 0.75, smoothstep(0.2, 0.8, high)) + 0.22 * sin(beat * 0.5 + s);
            float b = a + mix(0.55, 0.95, high) + 0.45 * sin(beat + s);
            elbow[i] = shoulder[i] + vec2(s * cos(a), sin(a)) * 0.125;
            hand[i] = elbow[i] + vec2(s * cos(b), sin(b)) * 0.125;
        }
        // body
        vec3 torso = limb(p, chest + vec2(-0.050, 0.018), chest + vec2(0.050, 0.018), 0.052, 0.052);
        vec3 belly = limb(p, chest, hips + vec2(0.0, 0.030), 0.090, 0.064);
        torso = belly.x < torso.x ? belly : torso;
        vec3 shirt = mix(vec3(0.93, 0.24, 0.20), vec3(0.97, 0.88, 0.72), step(0.55, fract((p.y - hips.y + (p.x - hips.x) * sway * 3.0) * 17.0)));
        part(col, limb(p, neck + vec2(0.0, -0.03), neck + vec2(0.0, 0.03), 0.028, 0.026), skin * 0.86, 0.028);
        part(col, torso, shirt, 0.080);
        for (int i = 0; i < 2; i++) {
            part(col, limb(p, elbow[i], hand[i], 0.026, 0.020), skin, 0.025);
            part(col, disc(p - hand[i] - normalize(hand[i] - elbow[i]) * 0.018, vec2(1.0), 0.027), skin, 0.026);
            part(col, limb(p, shoulder[i], elbow[i], 0.040, 0.030), shirt, 0.038);
        }
        // head
        if (abs(p.x - head.x) < 0.1 && abs(p.y - head.y) < 0.12) {
            part(col, disc(p - head - vec2(0.0, 0.010), vec2(1.0, 0.90), 0.074), hair, 0.05);
            part(col, disc(p - head - vec2(0.0, -0.008), vec2(1.0, 0.82), 0.056), skin, 0.055);
            vec3 fringe = disc(p - head - vec2(0.0, 0.030), vec2(1.0, 1.1), 0.064);
            fringe.x = max(fringe.x, -(p.y - head.y - 0.028 - 0.25 * abs(p.x - head.x + 0.02)));
            part(col, fringe, hair, 0.05);
            vec2 f = p - head - vec2(sin(time * 0.7) * 0.008, -0.004);
            float blink = step(0.06, fract(time * 0.31));
            float eyes = length(vec2(abs(f.x) - 0.021, f.y * mix(6.0, 1.0, blink))) - 0.0062;
            col = mix(col, vec3(0.10, 0.07, 0.08), smoothstep(0.002, -0.001, eyes));
            vec2 m = f + vec2(0.0, 0.030);
            float smile = max(abs(length(m - vec2(0.0, 0.014)) - 0.019) - 0.0030, m.y - 0.004);
            col = mix(col, vec3(0.62, 0.16, 0.16), smoothstep(0.002, -0.001, smile));
        }
        if (!room) col = mix(col, col * vec3(0.80, 1.12, 0.82), 0.25);     // the cloth colours what stands in front
    }
    col += (hash(uv * 913.0 + fract(time) * 7.0) - 0.5) * 0.035;
    calm = clamp(col, 0.0, 1.0);
    return calm;
}
"""

# ---------- first pass: geometry, colour and a rough cut-out ----------
DEVELOP = """
uniform vec4 crop;              // left, top, right, bottom
uniform int turn;               // quarter turns
uniform bool mirror;
uniform int key;                // 0 nothing, 1 a colour, 2 the learnt background
uniform vec3 keyColor;
uniform vec4 keying;            // tolerance, softness, spill, clean
uniform sampler2D plate, before;
vec2 place(vec2 uv) {
    uv = vec2(mix(crop.x, 1.0 - crop.z, uv.x), mix(crop.w, 1.0 - crop.y, uv.y));
    if (mirror) uv.x = 1.0 - uv.x;
    if (turn == 1) uv = vec2(1.0 - uv.y, uv.x);
    else if (turn == 2) uv = 1.0 - uv;
    else if (turn == 3) uv = vec2(uv.y, 1.0 - uv.x);
    return uv;
}
void main() {
    vec2 uv = gl_FragCoord.xy / size;
    vec3 calm;
    vec3 c = source(place(uv), calm);
    float a = 1.0;
    if (key == 1) {
        // Tints, not colours: a cloth with shadows and bright spots has one tint all over.
        vec2 k = tint(keyColor), t = tint(calm);
        float reach = max(length(k), 0.05);
        k /= reach;
        float along = dot(t, k) / reach, across = dot(t, vec2(-k.y, k.x)) / reach;
        float away = length(vec2(max(1.0 - along, 0.0), across));       // more saturated than the cloth is still cloth
        float from = 0.10 + 0.80 * keying.x;
        a = smoothstep(from, from + 0.04 + 0.5 * keying.y, away);
    } else if (key == 2) {
        vec4 p = texture(plate, uv);
        float y = luma(calm), empty = luma(p.rgb);
        // Skin like the wall behind it: a place with person at every side needs much less proof.
        vec2 x1 = vec2(0.03 * size.y / size.x, 0.0), y1 = vec2(0.0, 0.03);
        float inside = max(texture(before, uv + x1).a, texture(before, uv + 2.6 * x1).a)
                     * max(texture(before, uv - x1).a, texture(before, uv - 2.6 * x1).a)
                     * max(texture(before, uv + y1).a, texture(before, uv + 2.6 * y1).a)
                     * max(texture(before, uv - y1).a, texture(before, uv - 2.6 * y1).a);
        inside = smoothstep(0.05, 0.5, inside);
        float ratio = y / max(empty, 0.03), change = abs(y - empty);
        if (ratio < 1.0 && ratio > 0.4) change *= mix(0.4, 1.0, inside);    // darker with the same tint: only a shadow
        float away = 2.4 * distance(chroma(calm), chroma(p.rgb)) + 1.1 * change, less = mix(1.0, 0.2, inside);
        float from = (0.03 + 0.25 * keying.x) * less + 0.35 * p.a;          // more where the background is restless
        a = smoothstep(from, from + (0.02 + 0.25 * keying.y) * less, away);
        a = mix(a, texture(before, uv).a, 0.3);
    }
    result = vec4(key == 0 ? graded(c) : c, a);         // with a cut-out the next pass does it: the key compares raw colours
}
"""

# ---------- second pass, only with a cut-out: clean its edge and take the reflection of the cloth away ----------
FINISH = """
uniform sampler2D draft;
uniform int key;
uniform vec3 keyColor;
uniform vec4 keying;
void main() {
    vec2 uv = gl_FragCoord.xy / size;
    vec4 c = texture(draft, uv);
    vec2 d = (0.8 + 2.4 * keying.w) / size;
    float ring = texture(draft, uv + vec2(d.x, 0.0)).a + texture(draft, uv - vec2(d.x, 0.0)).a
               + texture(draft, uv + vec2(0.0, d.y)).a + texture(draft, uv - vec2(0.0, d.y)).a;
    vec2 e = d * (key == 2 ? 2.6 : 1.5);
    ring += texture(draft, uv + e).a + texture(draft, uv - e).a
          + texture(draft, uv + vec2(e.x, -e.y)).a + texture(draft, uv + vec2(-e.x, e.y)).a;
    float a = mix(c.a, (c.a * 2.0 + ring) * 0.1, min(1.0, keying.w * 1.6));
    a = smoothstep(0.06 + 0.42 * keying.w, 0.94 - 0.18 * keying.w, a);
    if (key == 1) {
        vec2 k = normalize(chroma(keyColor) + 1e-5), t = chroma(c.rgb);
        float along = dot(t, k), across = abs(dot(t, vec2(-k.y, k.x)));
        t -= k * max(along - across * 0.6, 0.0) * keying.z;
        float y = luma(c.rgb);
        c.rb = y + vec2(t.y / 0.713, t.x / 0.564);
        c.g = (y - 0.299 * c.r - 0.114 * c.b) / 0.587;
        c.rgb = clamp(c.rgb, 0.0, 1.0);
    }
    result = vec4(graded(c.rgb), a);
}
"""

# ---------- the learnt background: r, g, b and how restless each point is ----------
PLATE = """
uniform sampler2D draft, before;
uniform float share;            // of the new frame; 0..1
uniform bool learning;
void main() {
    vec2 uv = gl_FragCoord.xy / size;
    vec4 now = texture(draft, uv), old = texture(before, uv);
    if (share >= 1.0) { result = vec4(now.rgb, 0.0); return; }
    float amount = learning ? share : share * (1.0 - smoothstep(0.02, 0.2, now.a));     // follows the light of the room
    result = vec4(mix(old.rgb, now.rgb, amount),
                  learning ? mix(old.a, min(1.0, 4.0 * distance(now.rgb, old.rgb)), share) : old.a);
}
"""

# ---------- movement, on a small picture ----------
SMALL = """
uniform sampler2D picture;
void main() {
    vec2 uv = gl_FragCoord.xy / size, d = 0.25 / size;
    vec4 c = texture(picture, uv + d) + texture(picture, uv - d)
           + texture(picture, uv + vec2(d.x, -d.y)) + texture(picture, uv + vec2(-d.x, d.y));
    result = vec4(luma(c.rgb) * 0.25, c.a * 0.25, 0.0, 1.0);
}
"""

# Lucas-Kanade in two steps, coarse then fine. Flow is stored as (v * 127 + 128) / 255 with v = heights per frame * 8.
FLOW = """
uniform sampler2D now, old, before;
uniform bool cut;
uniform float scale;            // width / height
vec2 step_(vec2 uv, vec2 guess, float lod, float reach, out float sure) {
    vec2 px = reach / size;
    float xx = 1e-4, yy = 1e-4, xy = 0.0, xt = 0.0, yt = 0.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        vec2 q = uv + vec2(float(i), float(j)) * px * 1.5;
        float gx = textureLod(now, q + vec2(px.x, 0.0), lod).r - textureLod(now, q - vec2(px.x, 0.0), lod).r;
        float gy = textureLod(now, q + vec2(0.0, px.y), lod).r - textureLod(now, q - vec2(0.0, px.y), lod).r;
        float gt = textureLod(now, q, lod).r - textureLod(old, q - guess, lod).r;
        xx += gx * gx; yy += gy * gy; xy += gx * gy; xt += gx * gt; yt += gy * gt;
    }
    float det = xx * yy - xy * xy;
    sure = smoothstep(0.0, 0.004, det / (xx + yy));
    vec2 v = -vec2(yy * xt - xy * yt, xx * yt - xy * xt) / max(det, 1e-7);
    return clamp(v, -2.0, 2.0) * 2.0 * px;                                  // the gradient spans two steps
}
void main() {
    vec2 uv = gl_FragCoord.xy / size;
    float change = abs(textureLod(now, uv, 1.0).r - textureLod(old, uv, 1.0).r);
    float moving = smoothstep(0.025, 0.12, change);
    vec4 last = texture(before, uv);
    vec2 v = vec2(0.0), around = vec2(0.0);
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++)
        around += (texture(before, uv + vec2(float(i), float(j)) * 1.7 / size).rg * 255.0 - 128.0) / 127.0;
    around /= 9.0;
    float wide = abs(textureLod(now, uv, 3.0).r - textureLod(old, uv, 3.0).r) + change, sure = 0.0;
    if (wide > 0.012) {
        v = step_(uv, vec2(0.0), 2.0, 4.0, sure);
        float fine;
        v += step_(uv, v, 0.0, 1.3, fine);
        v = clamp(v * vec2(scale, 1.0) * 8.0, -1.0, 1.0);
    }
    // Where there is nothing to follow (a plain shirt), what moves around it says more than the measure.
    v = mix(around * (wide > 0.012 ? 1.0 : 0.8), v, 0.15 + 0.5 * sure);
    if (dot(v, v) < 2e-4) v = vec2(0.0);
    float motion = max(moving, last.b - 0.07);
    float soft = 0.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        vec2 q = uv + vec2(float(i), float(j)) * 7.0 / size;
        soft += cut ? textureLod(now, q, 3.0).g : texture(before, q).b;
    }
    soft = cut ? soft / 9.0 : max(motion * 0.6, soft / 9.0);
    result = vec4((v * 127.0 + 128.0) / 255.0, motion, soft);
}
"""

# For copies into a part of a bigger texture.
SLICE = """
uniform sampler2D picture;
uniform vec2 corner;
void main() { result = texture(picture, (gl_FragCoord.xy - corner) / size); }
"""

# ---------- what the browser sees ----------
VIEW_PICTURE = """
uniform sampler2D picture;
void main() { result = vec4(graded(texture(picture, gl_FragCoord.xy / size).rgb), 1.0); }
"""
VIEW_CUT = """
uniform sampler2D picture;
void main() {
    vec4 c = texture(picture, gl_FragCoord.xy / size);
    vec2 q = floor(gl_FragCoord.xy / 10.0);
    result = vec4(mix(vec3(0.30 + 0.14 * mod(q.x + q.y, 2.0)), c.rgb, c.a), 1.0);
}
"""
VIEW_MOTION = """
uniform sampler2D picture;
void main() {
    vec4 f = texture(picture, gl_FragCoord.xy / size);
    vec2 v = (f.rg * 255.0 - 128.0) / 127.0;
    float angle = atan(v.y, v.x + 1e-6);
    vec3 way = 0.5 + 0.5 * cos(angle + vec3(0.0, 2.1, 4.2));
    result = vec4(way * min(1.0, length(v) * 4.0) + f.b * 0.35 + f.a * vec3(0.05, 0.10, 0.18), 1.0);
}
"""

# ---------- what a shader gets ----------
UNIFORMS = """
uniform vec4 iCamera;
uniform vec4 iCameraClock;      // newest slice of the past, pictures per second, 1 with a learnt background, slices
uniform float cam_zoom;
uniform float cam_x;
uniform float cam_y;
"""
PAST_COLUMNS, PAST_ROWS, PAST_WIDTH = 4, 8, 256

_FIT = """
vec2 cameraScale() {                            // camera units in one unit of uv
    float zoom = cam_zoom > 0.0 ? cam_zoom : 1.0, wide = iResolution.x / iResolution.y, own = max(iCamera.w, 0.01);
    return (wide > own ? vec2(1.0, own / wide) : vec2(wide / own, 1.0)) / zoom;
}
vec2 cameraFit(vec2 uv) { return (uv - 0.5 - 0.5 * vec2(cam_x, cam_y)) * cameraScale() + 0.5; }
float cameraInside(vec2 c) { vec2 d = abs(c - 0.5); return step(max(d.x, d.y), 0.5001) * iCamera.x; }
"""
_CHANNEL = {
    "picture": """
vec4 camera(vec2 uv) { vec2 c = cameraFit(uv); return textureLod(iChannel%d, c, 0.0) * cameraInside(c); }
vec2 cameraTexel() { return 1.0 / (vec2(textureSize(iChannel%d, 0)) * cameraScale()); }
""",
    "flow": """
vec2 cameraFlow(vec2 uv) {
    vec2 c = cameraFit(uv);
    vec2 v = (textureLod(iChannel%d, c, 0.0).rg * 255.0 - 128.0) / 127.0;
    return dot(v, v) < 1e-3 ? vec2(0.0)
        : v * 0.125 * vec2(1.0 / max(iCamera.w, 0.01), 1.0) / cameraScale() * iCameraClock.y * cameraInside(c);
}
float cameraMotion(vec2 uv) { vec2 c = cameraFit(uv); return textureLod(iChannel%d, c, 0.0).b * cameraInside(c); }
float cameraSoft(vec2 uv) {
    vec2 c = cameraFit(uv), d = abs(c - 0.5);
    return textureLod(iChannel%d, c, 0.0).a * iCamera.x * (1.0 - smoothstep(0.5, 0.56, max(d.x, d.y)));
}
""",
    "past": """
vec4 cameraSlice(vec2 c, float back) {
    float slice = mod(iCameraClock.x - back + iCameraClock.w, iCameraClock.w);
    vec2 cell = vec2(mod(slice, %d.0), floor(slice / %d.0)), grid = vec2(%d.0, %d.0);
    vec2 half_ = 0.5 * grid / vec2(textureSize(iChannel%d, 0));
    return textureLod(iChannel%d, (cell + clamp(c, half_, 1.0 - half_)) / grid, 0.0);
}
vec4 cameraPast(vec2 uv, float age) {
    vec2 c = cameraFit(uv);
    float back = clamp(age, 0.0, 1.0) * (iCameraClock.w - 2.0), whole = floor(back);
    return mix(cameraSlice(c, whole), cameraSlice(c, whole + 1.0), back - whole) * cameraInside(c);
}
""",
    "plate": """
uniform vec3 iCameraGrade;      // the plate is kept as the camera saw it; this makes it match the picture
vec3 cameraPlate(vec2 uv) {
    vec2 c = cameraFit(uv);
    vec3 p = (textureLod(iChannel%d, c, 0.0).rgb - 0.5) * iCameraGrade.y + 0.5 + iCameraGrade.x;
    return clamp(mix(vec3(dot(p, vec3(0.299, 0.587, 0.114))), p, iCameraGrade.z), 0.0, 1.0) * cameraInside(c);
}
""",
}


def helpers(channels):
    """The functions for a pass whose camera channels are {part: channel number}."""
    code = UNIFORMS + _FIT
    for part, number in channels.items():
        text = _CHANNEL[part]
        if part == "past":
            code += text % (PAST_COLUMNS, PAST_COLUMNS, PAST_COLUMNS, PAST_ROWS, number, number)
        else:
            code += text.replace("%d", str(number))
    return code
