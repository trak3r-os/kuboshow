// Amiga Arcade, the demos: the picture on a turning slab, or at the end of a corridor made of itself.
// ch0 = video, ch1 = title picture.
// build.py makes three shaders of this file: MODE 0 turning cube, 1 corridor, and 1 with WAITING for the program that
// calculates for half a minute. One shader with everything stopped the picture of the Pi for 68 seconds.
// Mando: 1 = Beat
// Mando: 3 = Opening (x 40 seconds)
// Mando: 4 = Source (0 live capture, 1 recorded clip)
//! iChannel0 = textura:circuitos
//! iChannel1 = textura:circuitos
//! iChannel2 = textura:circuitos
#define MODE 1
#define WAITING
// ------------------------------------------------------------------ common to aa_screen and aa_stage (build.py glues it)
#define TAU 6.28318
#define T (float(iFrame) / 30.0)                    // seconds of this scene: the desk counts iFrame from 0
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float sat(float x) { return clamp(x, 0.0, 1.0); }
float ease(float x) { x = sat(x); return x * x * (3.0 - 2.0 * x); }
float rbox(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float fill(float d) { return 1.0 - smoothstep(-0.8, 0.8, d); }          // d in design pixels
float beat() { return max(mando1 * mando1, sat(iBand1)); }              // the beat clock, or the bass of the Amiga

// ---- the title picture of the program (1024 x 1024), addressed in its own pixels, y down
vec4 atlas(vec2 px) { return textureLod(iChannel1, vec2(px.x, 1024.0 - px.y) / 1024.0, 0.0); }
vec3 stamp(vec3 col, vec2 s, vec4 region, vec2 c, float w, float alpha) {
  vec2 v = (s - c) / vec2(w, w * region.w / region.z) + 0.5;
  if (v.x < 0.0 || v.y < 0.0 || v.x > 1.0 || v.y > 1.0) return col;
  vec4 a = atlas(region.xy + v * region.zw);
  return mix(col, a.rgb, a.a * alpha);
}
#define LOADING vec4(0.0, 640.0, 1024.0, 120.0)
#define SIGN vec4(0.0, 760.0, 1024.0, 128.0)
// the small moving label: two rows of 1024 x 64 that hold one text 2048 long
vec3 ticker(vec3 col, vec2 s, vec4 r, vec3 face) {                       // r = x0, y0, x1, y1
  if (s.x < r.x || s.y < r.y || s.x > r.z || s.y > r.w) return col;
  float v = (s.y - r.y) / (r.w - r.y);
  float x = mod((s.x - r.x) * 64.0 / (r.w - r.y) + T * 100.0, 2048.0);
  vec4 a = atlas(vec2(mod(x, 1024.0), 888.0 + floor(x / 1024.0) * 64.0 + v * 64.0));
  float edge = smoothstep(0.0, 24.0, min(s.x - r.x, r.z - s.x));
  return mix(col, mix(vec3(0.02, 0.0, 0.05), face, a.r), a.a * edge);
}

// ---- the live picture. q = 0..1 across the screen, y down
// the black bands of this program (top, bottom), written into its title picture: the screen leaves them out
// read once a pixel, by mainImage: every function here is copied wherever it is called, and the Pi stands still
// while it compiles them
vec2 BANDS;
void readBands() { BANDS = textureLod(iChannel1, vec2(8.0, 4.0) / 1024.0, 0.0).rg * 0.255; }
float aspect() { vec2 b = BANDS; return 1.3333 / (1.0 - b.x - b.y); }
vec4 fit(vec2 centre, float w, float h, float a) {      // the largest rectangle of aspect a: x, y, width, height
  w = min(w, h * a);
  return vec4(centre - vec2(w, w / a) * 0.5, w, w / a);
}
vec2 vuv(vec2 q) {                                  // mando4 = 1: a recorded clip, already cut to the Amiga picture
  vec2 b = BANDS;
  vec2 u = vec2(q.x, 1.0 - b.x - q.y * (1.0 - b.x - b.y));
  return mando4 > 0.5 ? u : mix(vec2(0.213, 0.043), vec2(0.853, 0.931), u);
}
vec3 video(vec2 q) {                                // crisp big pixels: the source is small
  vec2 ts = vec2(textureSize(iChannel0, 0));
  vec2 px = vuv(clamp(q, 0.0, 1.0)) * ts - 0.5, f = clamp((fract(px) - 0.5) * 1.7 + 0.5, 0.0, 1.0);
  return textureLod(iChannel0, (floor(px) + f + 0.5) / ts, 0.0).rgb;
}
// six points of the picture: rgb = the colour it lights the room with, a = 1 if it is only the Amiga's grey desktop
vec4 SURVEY;
void readSurvey() {
  vec3 sum = vec3(0.0); float grey = 1.0;
  for (int i = 0; i < 6; i++) {
    vec2 q = vec2(0.18 + 0.32 * float(i - (i / 3) * 3), 0.2 + 0.5 * float(i / 3));
    vec3 c = textureLod(iChannel0, vuv(q), 0.0).rgb;
    sum += c; grey *= step(length(c - vec3(0.688)), 0.06);
  }
  SURVEY = vec4(sum / 6.0, grey);
}
vec3 copper(vec3 col, float y, float centre, float h, float phase) {
  float d = (y - centre) / h;
  if (abs(d) >= 1.0) return col;
  float b = 1.0 - d * d;
  return pal(phase + d * 0.12) * (0.25 + 0.8 * b) + vec3(0.55) * b * b * b * b * b;
}
// what the screen shows: the Amiga, or copper bars while it is still on its desktop
vec3 screen(vec2 q) {
  if (SURVEY.a < 0.5) return video(q);
  vec3 c = vec3(0.01, 0.0, 0.04);
  for (int i = 0; i < 7; i++) c = copper(c, q.y, 0.5 + 0.4 * sin(T * 1.6 + float(i) * 0.55), 0.035, float(i) * 0.09);
  return stamp(c, q * vec2(800.0, 600.0), LOADING, vec2(400.0, 300.0), 520.0, 1.0);
}

// ---- the opening: the name of the program while the Amiga loads it
vec3 floppy(vec3 col, vec2 p) {                     // p = from its centre, 76 x 78 pixels
  if (abs(p.x) > 44.0 || abs(p.y) > 46.0) return col;
  float body = fill(rbox(p, vec2(38.0, 39.0), 6.0));
  vec3 c = vec3(0.1, 0.22, 0.75) + vec3(0.12) * sat(-p.y / 40.0);
  c = mix(c, vec3(0.8, 0.82, 0.85) - 0.25 * sat(p.x / 30.0), fill(rbox(p - vec2(4.0, -26.0), vec2(22.0, 13.0), 1.0)));
  c = mix(c, vec3(0.06, 0.1, 0.35), fill(rbox(p - vec2(12.0, -26.0), vec2(5.0, 10.0), 1.0)));
  c = mix(c, vec3(0.95, 0.93, 0.86), fill(rbox(p - vec2(0.0, 14.0), vec2(28.0, 23.0), 2.0)));
  c = mix(c, pal(0.0) * 0.8, fill(rbox(p - vec2(0.0, -2.0), vec2(28.0, 4.0), 0.0)));
  c = mix(c, vec3(0.25, 0.27, 0.35), fill(abs(mod(p.y, 9.0) - 4.5) - 1.0) * fill(rbox(p - vec2(0.0, 19.0), vec2(22.0, 13.0), 0.0)));
  return mix(col, c, body);
}
#ifndef WAITING
vec3 opening(vec2 s, float t, float len) {
  float k = beat();
  vec3 col = mix(vec3(0.01, 0.012, 0.055), vec3(0.075, 0.01, 0.1), s.y / 600.0);
  vec2 d = s - vec2(400.0, 250.0); float a = atan(d.y, d.x), r = length(d);
  col += pal(0.55) * pow(0.5 + 0.5 * sin(a * 14.0 + t * 0.7), 5.0) * smoothstep(60.0, 520.0, r) * 0.2;
  float n = floor(a * 38.0), h = hash(vec2(n, 3.0)), z = fract(h * 7.0 + t * (0.18 + 0.2 * h));
  col += vec3(0.8, 0.85, 1.0) * smoothstep(5.0 + 16.0 * z, 0.0, abs(r - z * z * 560.0)) * step(0.45, h)
         * smoothstep(0.32, 0.05, abs(fract(a * 38.0) - 0.5)) * z;
  for (int i = 0; i < 3; i++) {
    float f = float(i);
    col = copper(col, s.y, 34.0 + 22.0 * sin(t * 1.9 + f * 0.8), 8.0, f * 0.13 + t * 0.06);
    col = copper(col, s.y, 476.0 + 20.0 * sin(t * 1.9 + f * 0.8 + 3.14), 8.0, 0.5 + f * 0.13 + t * 0.06);
  }
  float land = 1.0 - pow(1.0 - sat(t / 0.75), 3.0);
  vec2 q = (s - vec2(400.0, 252.0)) / (mix(2.6, 0.97, land) + 0.03 * k);
  q.y += 6.0 * sin(q.x * 0.014 - t * 2.8);
  vec2 v = q / vec2(800.0, 500.0) + 0.5;
  if (v.x > 0.0 && v.y > 0.0 && v.x < 1.0 && v.y < 1.0) {
    vec4 w = atlas(v * vec2(1024.0, 640.0));
    float shine = smoothstep(0.06, 0.0, abs(fract(v.x * 0.55 + v.y * 0.2 - t * 0.32) - 0.5));
    col = mix(col, w.rgb * (1.0 + 0.5 * shine) + 0.18 * shine, w.a * sat(t / 0.25));
  }
  col = stamp(col, s, LOADING, vec2(430.0, 522.0), 430.0, 0.72 + 0.28 * sin(t * 4.0));
  col = floppy(col, s - vec2(140.0, 532.0 + 4.0 * sin(t * 2.4)));
  if (s.x > 222.0 && s.x < 658.0 && s.y > 558.0 && s.y < 584.0) {      // progress bar in copper blocks
    float done = sat(t / max(len - 0.3, 0.5));
    col = mix(col, vec3(0.02, 0.0, 0.06), fill(rbox(s - vec2(440.0, 571.0), vec2(214.0, 11.0), 3.0)));
    float cell = floor((s.x - 230.0) / 17.5), on = step((cell + 0.5) / 24.0, done);
    if (s.x > 230.0 && s.x < 650.0 && abs(s.y - 571.0) < 7.0 && fract((s.x - 230.0) / 17.5) < 0.75)
      col = mix(vec3(0.09, 0.07, 0.17), pal(cell / 30.0 + t * 0.1) * (1.15 - abs(s.y - 569.0) * 0.07), on);
  }
  return col;
}
#endif

#ifdef WAITING
// ---- the long wait: a program that calculates for half a minute with a black screen (ch2 = the messages)
float segment(vec2 p, vec2 half_) { return rbox(p, half_, min(half_.x, half_.y)); }
float digit(vec2 p, int d) {                            // seven segments, 30 x 54
  int m = d == 0 ? 63 : d == 1 ? 6 : d == 2 ? 91 : d == 3 ? 79 : d == 4 ? 102 : d == 5 ? 109 : d == 6 ? 125 : d == 7 ? 7 : d == 8 ? 127 : 111;
  float r = 1e3;
  if ((m & 1) != 0) r = min(r, segment(p - vec2(0.0, -24.0), vec2(11.0, 3.6)));
  if ((m & 2) != 0) r = min(r, segment(p - vec2(13.0, -12.0), vec2(3.6, 11.0)));
  if ((m & 4) != 0) r = min(r, segment(p - vec2(13.0, 12.0), vec2(3.6, 11.0)));
  if ((m & 8) != 0) r = min(r, segment(p - vec2(0.0, 24.0), vec2(11.0, 3.6)));
  if ((m & 16) != 0) r = min(r, segment(p - vec2(-13.0, 12.0), vec2(3.6, 11.0)));
  if ((m & 32) != 0) r = min(r, segment(p - vec2(-13.0, -12.0), vec2(3.6, 11.0)));
  if ((m & 64) != 0) r = min(r, segment(p, vec2(11.0, 3.6)));
  return r;
}
vec3 opening(vec2 s, float t, float len) {
  float k = beat(), done = sat(t / (len - 0.5)), go = ease((t - len + 3.5) / 3.5);
  vec3 col = mix(vec3(0.012, 0.006, 0.03), vec3(0.13, 0.04, 0.015), s.y / 600.0);
  // golden dust spiralling in, more of it the further the sums get
  vec2 d = s - vec2(400.0, 330.0); float r = length(d), a = atan(d.y, d.x) + r * 0.0045 - t * 0.35;
  float n = floor(a * 30.0), h = hash(vec2(n, 11.0)), z = fract(h * 7.0 - t * (0.08 + 0.12 * h));
  col += mix(vec3(1.0, 0.45, 0.1), vec3(1.0, 0.92, 0.55), h) * smoothstep(9.0, 0.0, abs(r - 60.0 - z * 520.0))
         * smoothstep(0.3, 0.05, abs(fract(a * 30.0) - 0.5)) * step(1.0 - 0.3 - 0.7 * done, fract(h * 13.0)) * (0.4 + 0.6 * z);
  if (abs(s.y - 300.0) > 250.0) for (int i = 0; i < 3; i++) {
    float f = float(i);
    col = copper(col, s.y, 14.0 + 10.0 * sin(t * 1.9 + f * 0.8), 6.0, 0.95 + f * 0.05 + t * 0.03);
    col = copper(col, s.y, 586.0 + 10.0 * sin(t * 1.9 + f * 0.8 + 3.14), 6.0, f * 0.05 + t * 0.03);
  }
  // the title lands, then moves up to make room
  float land = 1.0 - pow(1.0 - sat(t / 0.75), 3.0), up = ease((t - 4.0) / 1.2);
  vec2 q = (s - vec2(400.0, mix(270.0, 130.0, up))) / mix(mix(2.6, 0.97, land), 0.5, up);
  q.y += 6.0 * sin(q.x * 0.014 - t * 2.8);
  vec2 v = q / vec2(800.0, 500.0) + 0.5;
  if (v.x > 0.0 && v.y > 0.0 && v.x < 1.0 && v.y < 1.0) {
    vec4 w = atlas(v * vec2(1024.0, 640.0));
    float shine = smoothstep(0.06, 0.0, abs(fract(v.x * 0.55 + v.y * 0.2 - t * 0.32) - 0.5));
    col = mix(col, w.rgb * (1.0 + 0.5 * shine) + 0.18 * shine, w.a * sat(t / 0.25));
  }
  if (up <= 0.0) return col;
  col = stamp(col, s, LOADING, vec2(400.0, 238.0), 480.0, up * (0.75 + 0.25 * sin(t * 4.0)));
  // vector balls: a ring that folds into a knot and back, then bursts
  vec2 c = s - vec2(400.0, 346.0);
  if (abs(c.x) < 232.0 && abs(c.y) < 86.0) {
    float spin = t * (0.8 + 1.4 * go), fold = 0.5 - 0.5 * cos(t * 0.45), best = -1e3;
    float ct = cos(spin * 0.6), st = sin(spin * 0.6);
    vec3 ball = vec3(0.0); float hit = 0.0;
    for (int i = 0; i < 12; i++) {
      float u = float(i) * 0.52360 + spin;                        // 2 pi / 12
      vec3 p = vec3(cos(u), sin(u * 3.0) * 0.55 * fold, sin(u));
      p.xz *= 1.0 - 0.35 * fold * (0.5 + 0.5 * cos(u * 2.0 - spin));
      p.yz = mat2(0.906, 0.423, -0.423, 0.906) * p.yz;
      p.xy = mat2(ct, st, -st, ct) * p.xy * vec2(1.0) ;
      float persp = 1.0 / (1.0 + p.z * 0.28), rad = 15.0 * persp * up;
      vec2 o = c - p.xy * vec2(190.0, 66.0) * persp * up * (1.0 + go * 1.6);
      float l = length(o);
      if (l < rad && -p.z > best) {
        best = -p.z; hit = fill(l - rad);
        float lum = sat(1.0 - length(o + rad * 0.35) / (rad * 1.5));
        vec3 gold = mod(float(i), 3.0) < 0.5 ? vec3(1.0, 0.72, 0.18) : mod(float(i), 3.0) < 1.5 ? vec3(1.0, 0.36, 0.08) : vec3(1.0, 0.9, 0.55);
        ball = gold * (0.18 + 0.95 * lum) + vec3(0.9) * pow(lum, 6.0);
      }
    }
    col = mix(col, ball, hit);
  }
  // how far the sums are
  if (abs(s.y - 462.0) < 46.0 && s.x > 322.0 && s.x < 530.0) {     // only here: it is half of the cost of the picture
  int pct = int(done * 100.0 + 0.5), i = int(clamp((s.x - 330.0) / 44.0, 0.0, 2.0)), div = i == 0 ? 100 : i == 1 ? 10 : 1;
  if (s.x < 462.0 && (pct >= div || i == 2)) {
    float dd = digit(s - vec2(352.0 + 44.0 * float(i), 462.0), (pct / div) % 10);
    col += vec3(1.0, 0.6, 0.15) * exp(-max(dd, 0.0) * 0.2) * 0.25;
    col = mix(col, vec3(1.0, 0.85, 0.4), fill(dd));
  }
  vec2 pc = s - vec2(492.0, 462.0);                               // the percent sign
  float sign_ = min(min(abs(length(pc - vec2(-9.0, -14.0)) - 7.0) - 2.6, abs(length(pc - vec2(9.0, 14.0)) - 7.0) - 2.6),
                    segment(mat2(0.819, -0.574, 0.574, 0.819) * pc, vec2(3.0, 27.0)));
  col = mix(col, vec3(1.0, 0.85, 0.4), fill(sign_));
  }
  if (abs(s.y - 508.0) < 13.0 && abs(s.x - 400.0) < 264.0) {
    col = mix(col, vec3(0.02, 0.0, 0.04), fill(rbox(s - vec2(400.0, 508.0), vec2(262.0, 11.0), 3.0)));
    float cell = floor((s.x - 144.0) / 16.0), on = step((cell + 0.5) / 32.0, done);
    if (abs(s.y - 508.0) < 7.0 && abs(s.x - 400.0) < 256.0 && fract((s.x - 144.0) / 16.0) < 0.75)
      col = mix(vec3(0.12, 0.06, 0.05), mix(vec3(0.9, 0.2, 0.05), vec3(1.0, 0.9, 0.4), cell / 32.0) * (1.1 + 0.3 * sin(t * 6.0 - cell * 0.5)), on);
  }
  col = floppy(col, s - vec2(122.0, 462.0 + 5.0 * sin(t * 2.4)));
  col = floppy(col, s - vec2(678.0, 462.0 + 5.0 * sin(t * 2.4 + 2.0)));
  // what it is doing, one line after another
  float each = (len - 5.0) / 8.0, m = clamp(floor((t - 5.0) / each), 0.0, 7.0), in_ = fract(max(t - 5.0, 0.0) / each);
  vec2 mv = (s - vec2(400.0 + 700.0 * pow(1.0 - sat(in_ * 7.0), 3.0), 551.0)) / vec2(640.0, 80.0) + 0.5;
  if (t > 5.0 && mv.x > 0.0 && mv.y > 0.0 && mv.x < 1.0 && mv.y < 1.0) {
    vec4 w = textureLod(iChannel2, vec2(mv.x, 1.0 - (m + mv.y) / 8.0), 0.0);
    col = mix(col, w.rgb, w.a * sat((1.0 - in_) * 8.0));
  }
  return col;
}
#endif

#if MODE == 0
// ---- the cube: four faces of the shape of the visible picture (2a wide, 2 high, 2a deep)
// want = where this pixel shows the title card: x, y, how much, how bright (mainImage draws it, once)
vec3 cube(vec2 s, float t2, out vec4 want) {
  want = vec4(0.0);
  float t = T, k = beat(), wide = aspect(), len = mando3 * 40.0;
  vec2 p = vec2(s.x - 400.0, 300.0 - s.y) / 300.0;
  vec3 amb = SURVEY.rgb;
  // turns: one at once (card to picture), then one every 11 seconds
  float first = ease((t2 - 1.0) / 1.3), n = max(t2 - 12.0, 0.0) / 11.0;
  float later = floor(n) + ease(fract(n) * 11.0 / 1.6) * step(12.0, t2);
  float moving = sin(3.14159 * sat((t2 - 1.0) / 1.3)) + sin(3.14159 * sat(fract(n) * 11.0 / 1.6)) * step(12.0, t2);
  float settle = sat((t2 - 2.3) / 2.0);
  float yaw = 1.5708 * (first + later) + 0.3 * sin((t2 - 2.3) * 0.5) * settle;
  float pitch = -0.06 * settle * (1.0 + sin(t * 0.37)) - 0.13 * moving;
  float back = ease(t2 / 1.0);
  float D = 3.2 / mix(1.0, min(0.72, 1.1 / wide), back) + wide;
  float cy = cos(yaw), sy = sin(yaw), cx = cos(pitch), sx = sin(pitch);
  mat3 R = mat3(cy, 0.0, sy, 0.0, 1.0, 0.0, -sy, 0.0, cy) * mat3(1.0, 0.0, 0.0, 0.0, cx, -sx, 0.0, sx, cx);
  vec3 o = R * vec3(0.0, 0.0, -D), size = vec3(wide, 1.0, wide);
  // background: rays, rings and dust, tinted by the demo itself
  vec2 bp = p - vec2(0.0, 0.07);
  float r = length(bp), a = atan(bp.y, bp.x);
  vec3 tint = mix(pal(0.0), amb * 2.0, 0.45);
  vec3 col = vec3(0.008, 0.012, 0.045) + tint * pow(0.5 + 0.5 * sin(a * 16.0 + t * 0.8 + mando3 * 9.0), 6.0) * smoothstep(0.35, 1.5, r) * 0.3
           + tint * exp(-r * 1.9) * (0.35 + 0.25 * k);
  col += pal(0.3) * exp(-abs(fract(r * 1.7 - t * 0.5) - 0.5) * 24.0) * 0.2 * smoothstep(0.6, 1.1, r);
  float an = floor(a * 30.0), h = hash(vec2(an, 7.0)), z = fract(h * 5.0 + t * (0.1 + 0.15 * h));
  col += vec3(0.8, 0.9, 1.0) * smoothstep(0.035, 0.0, abs(r - z * z * 1.9)) * step(0.6, h) * z * smoothstep(0.3, 0.05, abs(fract(a * 30.0) - 0.5));
  float floorY = mix(-1.3, -0.775, back);
  bool mirrored = p.y < floorY;
  vec2 sp = p;
  if (mirrored) {
    sp.y = 2.0 * floorY - p.y; sp.x += 0.008 * sin(p.y * 80.0 + t * 3.0);
    vec2 g = vec2(p.x / (floorY - p.y + 0.12), 0.45 / (floorY - p.y + 0.12) + t * 0.8);
    col = vec3(0.005, 0.008, 0.028) + pal(0.45) * smoothstep(0.07, 0.0, min(abs(fract(g.x * 1.6) - 0.5), abs(fract(g.y * 1.6) - 0.5))) * sat((floorY - p.y) * 7.0) * 0.5;
    col += tint * exp(-(floorY - p.y) * 14.0) * 0.45;
  }
  vec3 d = R * normalize(vec3(sp - vec2(0.0, 0.07 * back), 3.2));
  vec3 inv = 1.0 / d, n0 = -inv * o, n1 = abs(inv) * size, t1 = n0 - n1, t2v = n0 + n1;
  float tn = max(max(t1.x, t1.y), t1.z), tf = min(min(t2v.x, t2v.y), t2v.z);
  if (tn < tf && tf > 0.0) {
    vec3 h3 = o + d * tn;
    vec3 nn = step(vec3(tn), t1) * -sign(d);
    vec3 face; float gain = 0.72 + 0.28 * sat(dot(nn, -normalize(d)) * 1.25);
    float seen = mirrored ? 0.36 * sat(1.0 - (floorY - p.y) * 2.6) : 1.0;
    if (abs(nn.y) > 0.5) {
      vec2 g = h3.xz * 2.2;
      face = pal(0.55) * (0.12 + smoothstep(0.08, 0.0, min(abs(fract(g.x) - 0.5), abs(fract(g.y) - 0.5))) * 0.8);
    } else {
      vec2 q = vec2(dot(h3, vec3(-nn.z, 0.0, nn.x)) / wide, -h3.y) * 0.5 + 0.5;
      vec2 in_ = (q - 0.5) / mix(1.0, 0.965, back) + 0.5;
      float edge = max(abs(in_.x - 0.5), abs(in_.y - 0.5)) - 0.5;
      if (edge > 0.0) face = pal(0.5 + dot(nn, vec3(0.2, 0.0, 0.1))) * (1.0 + 0.45 * k) + vec3(0.6) * step(edge, 0.004);
      else if (nn.z < -0.5 && t2 < 3.0) { face = col; want = vec4((in_.x - 0.5) * 600.0 * wide + 400.0, in_.y * 600.0, seen, gain); }
      else face = screen(in_);
      if (want.z == 0.0) face *= gain;
    }
    col = mix(col, face, seen);
  }
  return col;
}

#else
// ---- the corridor: the picture at its end, its own image running past on the walls
vec4 end_() { return fit(vec2(400.0, 298.0), 620.0, 440.0, aspect()); }
vec3 corridor(vec2 s) {
  float t = T, k = beat();
  vec4 sc = end_();
  vec2 q = (s - vec2(400.0, 298.0)) / (sc.zw * 0.5);
  float m = max(abs(q.x), abs(q.y));
  if (m <= 1.0) return screen(q * 0.5 + 0.5);
  bool side = abs(q.x) > abs(q.y);
  float along = side ? q.y / m : q.x / m;
  float depth = log(m) * 6.5 - t * 0.85;
  float id = floor(depth), f = fract(depth);
  float h = hash(vec2(id, side ? sign(q.x) * 2.0 : sign(q.y)));
  vec3 amb = SURVEY.rgb;
  // each panel holds the picture, lying on its wall
  float across = (f - 0.5) / 0.84 + 0.5, lane = (along * 0.5 + 0.5 - 0.5) / 0.9 + 0.5;
  vec2 v = side ? vec2(q.x > 0.0 ? across : 1.0 - across, lane) : vec2(lane, q.y > 0.0 ? across : 1.0 - across);
  vec3 col = vec3(0.01, 0.008, 0.03);
  if (abs(across - 0.5) < 0.5 && abs(lane - 0.5) < 0.5) {
    vec3 c = textureLod(iChannel0, vuv(v), 0.0).rgb;
    float l = dot(c, vec3(0.3, 0.6, 0.1));
    col = mix(c, l * pal(h + l * 0.35) * 1.7, step(0.5, h) * 0.75) * 0.82;
  }
  col += pal(0.12 * id + 0.5) * exp(-min(f, 1.0 - f) * 22.0) * (0.7 + 0.6 * k);          // ribs
  col += pal(0.6) * smoothstep(0.045, 0.0, abs(abs(along) - 1.0)) * 0.9;                 // corners
  col *= mix(0.35, 1.0, sat((m - 1.0) * 3.2));
  col += (amb * 0.9 + pal(0.5) * 0.25) * exp(-(m - 1.0) * 9.0) * (0.8 + 0.4 * k);
  // the frame of the screen
  float be = rbox(s - vec2(400.0, 298.0), sc.zw * 0.5, 4.0);
  col = mix(col, vec3(0.015, 0.01, 0.03), fill(be - 9.0));
  col += pal(0.05) * fill(abs(be - 7.0) - 2.2) * (0.9 + 0.5 * k) + vec3(0.8) * fill(abs(be - 1.5) - 1.0);
  return col;
}
#endif

// the title card and the stage are chosen first and drawn once (see aa_screen.glsl)
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy, s = vec2(uv.x * 800.0, (1.0 - uv.y) * 600.0);
  float len = mando3 * 40.0, t = T, e = (t - len) / 1.3;
  readBands();
  vec4 want = vec4(s, 1.0, 1.0);                       // the title card: x, y, how much, how bright
  vec3 col = vec3(0.0), add = vec3(0.0);
  if (e > 0.0) {
    readSurvey();
#if MODE == 0
    col = cube(s, t - len, want);
#else
    float stage = 1.0;
    want.z = 0.0;
    if (e < 1.0) {                                     // the title card flies to the end of the corridor
      float m = ease(e / 0.65), on = sat((e - 0.65) / 0.35);
      vec4 now = mix(vec4(0.0, 0.0, 800.0, 600.0), end_(), m);
      vec2 q = (s - now.xy) / now.zw;
      if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) {
        want = vec4((q - 0.5) * vec2(600.0 * now.z / now.w, 600.0) + vec2(400.0, 300.0), 1.0 - on, 1.0);
        add = vec3(0.6) * sin(on * 3.14159) * sat(1.0 - abs(q.y - 0.5) * 2.0);
      } else stage = sat(e * 3.0);
    }
    col = corridor(s) * stage;
#endif
  }
  if (want.z > 0.0) col = mix(col, opening(want.xy, t, len) * want.w, want.z);
  col += add;
  if (e > 0.0) col = ticker(col, s, vec4(40.0, 574.0, 760.0, 598.0), mix(vec3(1.0), pal(s.x * 0.0009 - t * 0.1), 0.55));
  fragColor = vec4(col, 1.0);
}
