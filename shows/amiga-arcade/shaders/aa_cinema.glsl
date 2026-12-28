// Amiga Arcade: the Amiga picture big in a frame, after a title opening. ch0 = video, ch1 = title picture.
// build.py makes one shader for each MODE of this file: 0 arcade cabinet, 1 CRT room, 2 cinema, 3 neon horizon,
// 4 old monitor. One shader with all five stopped the picture of the Pi for 194 seconds while it compiled.
// Mando: 1 = Beat
// Mando: 3 = Opening (x 40 seconds)
// Mando: 4 = Source (0 live capture, 1 recorded clip)
//! iChannel0 = textura:circuitos
//! iChannel1 = textura:circuitos
#define MODE 2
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

// ---- the screen rectangle of each frame: x, y (top left), width, height; its shape is that of the visible picture
vec4 rect() {
  float a = aspect();
#if MODE == 0
  return fit(vec2(400.0, 316.0), 672.0, 434.0, a);
#elif MODE == 1
  return fit(vec2(400.0, 268.0), 672.0, 444.0, a);
#elif MODE == 2
  return fit(vec2(400.0, 276.0), 690.0, 466.0, a);
#elif MODE == 3
  return fit(vec2(400.0, 250.0 + 5.0 * sin(T * 0.9)), 704.0, 444.0, a);
#else
  return fit(vec2(400.0, 265.0), 600.0, 450.0, a);
#endif
}
// the title card drawn into a smaller (or wider) rectangle without squashing it
vec2 cardAt(vec2 q, vec4 r) { return (q - 0.5) * vec2(600.0 * r.z / r.w, 600.0) + vec2(400.0, 300.0); }

#if MODE == 0
// ---- 0: arcade cabinet, its lit sign, joystick and buttons
vec3 framed(vec2 s, vec4 sc) {
  float t = T, k = beat();
  vec2 q = (s - sc.xy) / sc.zw;
  if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) {
    vec3 c = screen(q) * (1.14 - 0.3 * pow(abs(q.x - 0.5) * 2.0, 8.0) - 0.3 * pow(abs(q.y - 0.5) * 2.0, 8.0));
    return c * (0.95 + 0.05 * sin(s.y * 2.1));
  }
  vec3 amb = SURVEY.rgb;
  // the arcade room
  vec3 col = vec3(0.012, 0.008, 0.035);
  vec2 g = vec2(abs(s.x - 400.0) - 362.0, s.y);
  col += pal(0.62 + 0.1 * step(400.0, s.x)) * exp(-abs(g.x - 30.0) * 0.09) * (0.5 + 0.3 * sin(s.y * 0.02 - t * 2.0));
  col += amb * exp(-max(g.x, 0.0) * 0.03) * 0.35;
  float body = fill(rbox(s - vec2(400.0, 300.0), vec2(360.0, 330.0), 26.0));
  // side art: racing stripes sliding up
  vec3 side = vec3(0.05, 0.02, 0.13);
  float run = (abs(s.x - 400.0) * 1.6 + s.y) * 0.02 - t * 0.55;
  float band = fract(run * 0.5);
  side = mix(side, pal(floor(band * 4.0) * 0.11), step(band, 0.62) * step(0.08, fract(band * 6.45)));
  side *= 0.62 + 0.38 * smoothstep(300.0, 360.0, abs(s.x - 400.0));
  vec3 cab = side + amb * exp(-max(rbox(s - (sc.xy + sc.zw * 0.5), sc.zw * 0.5, 4.0), 0.0) * 0.045) * 0.6;
  // chrome edges
  cab += pal(0.5) * fill(abs(abs(s.x - 400.0) - 354.0) - 3.0) * (0.8 + 0.5 * k);
  col = mix(col, cab, body);
  // screen bezel
  float be = rbox(s - (sc.xy + sc.zw * 0.5), sc.zw * 0.5, 2.0);
  col = mix(col, vec3(0.008) + amb * 0.12, fill(be - 12.0));
  col += pal(0.08) * fill(abs(be - 13.0) - 2.0) * (0.55 + 0.75 * k);
  // the lit sign
  float sign_ = rbox(s - vec2(400.0, 45.0), vec2(302.0, 39.0), 8.0);
  if (sign_ < 24.0) {
    vec3 lit = mix(vec3(0.05, 0.02, 0.2), pal(0.55) * 0.55, sat(1.0 - abs(s.x - 400.0) / 330.0)) * (0.85 + 0.25 * k);
    lit += pal(0.62) * pow(0.5 + 0.5 * sin(atan(s.y - 46.0, s.x - 400.0) * 18.0 + t * 1.2), 6.0) * 0.25;
    lit = stamp(lit, s, SIGN, vec2(400.0, 46.0), 580.0, 1.0);
    lit += vec3(0.25) * smoothstep(40.0, 0.0, abs(s.x - 400.0 - 900.0 * (fract(t * 0.16) - 0.5) + s.y - 45.0));
    col = mix(col, lit, fill(sign_));
    col = mix(col, vec3(0.75, 0.72, 0.8), fill(abs(sign_ - 2.0) - 2.0));
    vec2 b = vec2(mod(s.x - 98.0 + 9.0, 40.2667) - 9.0, abs(s.y - 45.0) - 39.0);     // bulbs chasing round it
    if (abs(s.x - 400.0) < 312.0) {
      float n = floor((s.x - 98.0 + 9.0) / 40.2667);
      float on = step(mod(n - floor(t * 5.0) * sign(s.y - 45.0), 3.0), 0.5);
      col = mix(col, mix(vec3(0.3, 0.16, 0.05), vec3(1.0, 0.92, 0.6), on), fill(length(b - vec2(0.0, -2.0)) - 4.0));
      col += vec3(1.0, 0.7, 0.2) * on * exp(-length(b - vec2(0.0, -2.0)) * 0.22) * 0.35;
    }
  }
  // control panel
  if (s.y > 541.0 && abs(s.x - 400.0) < 352.0) {
    float depth = (s.y - 541.0) / 59.0;
    vec3 p = vec3(0.09, 0.07, 0.17) + 0.14 * (1.0 - depth) + amb * 0.25 * (1.0 - depth);
    p += pal(0.08) * fill(s.y - 544.0) * 0.8;
    // ball-top joystick
    float lean = 14.0 * sin(t * 2.3) * sin(t * 0.7);
    vec2 j = s - vec2(150.0, 588.0);
    p = mix(p, vec3(0.02), fill(length(j * vec2(1.0, 2.6)) - 34.0));
    float stem = clamp(-j.y / 26.0, 0.0, 1.0);
    p = mix(p, vec3(0.75, 0.77, 0.82), fill(length(j - vec2(lean * stem, -26.0 * stem)) - 4.0));
    vec2 ball = j - vec2(lean, -30.0);
    p = mix(p, vec3(0.95, 0.08, 0.1) * (1.1 - 0.4 * sat((ball.x + ball.y) / 20.0)) + vec3(0.8) * fill(length(ball + 4.5) - 3.0), fill(length(ball) - 15.0));
    for (int i = 0; i < 3; i++) {                                    // buttons
      float f = float(i), press = step(0.6, sin(t * 3.1 + f * 2.1) * sin(t * 1.3 + f));
      vec2 b = (s - vec2(610.0 + 46.0 * f, 577.0 - 6.0 * f)) * vec2(1.0, 1.5);
      p = mix(p, vec3(0.02), fill(length(b - vec2(0.0, 3.0)) - 20.0));
      vec3 bc = pal(f * 0.3 + 0.05) * (0.7 + 0.6 * press);
      p = mix(p, bc + vec3(0.5) * fill(length(b + vec2(5.0, 6.0 - press * 3.0)) - 4.0), fill(length(b + vec2(0.0, 2.0 - press * 4.0)) - 16.0));
    }
    p = mix(p, vec3(0.015, 0.0, 0.03), fill(rbox(s - vec2(390.0, 572.0), vec2(172.0, 17.0), 6.0)));
    p = ticker(p, s, vec4(222.0, 558.0, 558.0, 586.0), vec3(1.0, 0.75, 0.2) * (0.85 + 0.15 * sin(s.x * 1.9)));
    col = mix(col, p, body);
  }
  return col;
}
#endif

#if MODE == 1
// ---- 1: a CRT set in a dark room; its picture lights the wall and the desk
vec3 framed(vec2 s, vec4 sc) {
  float t = T, k = beat();
  vec2 q = (s - sc.xy) / sc.zw;
  if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) {
    vec2 b = q - 0.5; vec2 w = b * (1.0 + 0.022 * dot(b, b)) + 0.5;      // the glass bulges a little
    vec3 c = screen(w) * 1.12;
    c *= 0.94 + 0.06 * sin(s.y * 2.1);
    c *= fill(rbox(s - (sc.xy + sc.zw * 0.5), sc.zw * 0.5, 18.0));
    c += vec3(0.05) * smoothstep(0.5, 0.0, abs(q.x + q.y * 0.6 - 0.35)) * (1.0 - q.y);
    return c;
  }
  vec3 amb = SURVEY.rgb;
  amb = mix(amb, pal(0.0) * 0.35, 0.25) * 1.25;
  vec2 mid = sc.xy + sc.zw * 0.5;
  float away = max(rbox(s - mid, sc.zw * 0.5 + 30.0, 30.0), 0.0);
  // wall paper
  vec2 wp = mod(s + vec2(0.0, 24.0 * step(24.0, mod(s.x, 48.0))), vec2(24.0, 48.0)) - vec2(12.0, 24.0);
  float motif = fill(abs(abs(wp.x) + abs(wp.y) * 0.6 - 8.0) - 1.6);
  vec3 col = (vec3(0.05, 0.035, 0.085) + motif * 0.05) * (0.45 + amb * 3.4 * exp(-away * 0.022) + 0.5 * exp(-away * 0.01));
  col += amb * exp(-away * 0.05) * 0.8;
  // speakers either side, pumping with the sound
  vec2 sp = vec2(abs(s.x - 400.0) - 366.0, s.y - 440.0);
  if (sc.z < 620.0 && abs(sp.x) < 36.0 && abs(sp.y) < 92.0) {
    col = mix(col, vec3(0.035, 0.028, 0.045) + amb * 0.12, fill(rbox(sp, vec2(32.0, 88.0), 6.0)));
    for (int i = 0; i < 2; i++) {
      vec2 c = sp - vec2(0.0, i == 0 ? -42.0 : 32.0); float rad = (i == 0 ? 17.0 : 27.0) * (1.0 + 0.09 * k);
      float l = length(c);
      col = mix(col, vec3(0.02) + vec3(0.14) * sat(sin(l * 0.8)) * 0.6 + amb * 0.22 * sat(-c.y / rad), fill(l - rad));
      col += pal(0.5) * fill(abs(l - rad) - 1.3) * (0.35 + 0.8 * k);
    }
  }
  // the desk
  float foot = sc.y + sc.w + 46.0, chin = sc.y + sc.w + 25.0;
  if (s.y > foot) {
    vec3 wood = vec3(0.09, 0.045, 0.025) * (0.8 + 0.2 * sin(s.x * 0.05 + 3.0 * sin(s.y * 0.17)) + 0.12 * sin(s.y * 1.3));
    float depth = (s.y - foot) / (600.0 - foot);
    wood += wood * amb * 4.0 * exp(-abs(s.x - 400.0) * 0.004);
    float rx = (s.x - sc.x) / sc.z;
    if (rx > 0.0 && rx < 1.0) wood += video(vec2(rx + 0.008 * sin(s.y * 0.7), 1.0 - depth * 0.55)) * 0.22 * (1.0 - depth) * smoothstep(0.0, 0.15, min(rx, 1.0 - rx));
    col = wood * (1.0 - 0.45 * depth) + pal(0.1) * fill(s.y - foot - 2.0) * 0.12;
  }
  // the set
  vec2 box = s - vec2(400.0, (sc.y - 26.0 + foot) * 0.5);
  float d = rbox(box, vec2(sc.z * 0.5 + 30.0, (foot - sc.y + 26.0) * 0.5), 34.0);
  vec3 shell = mix(vec3(0.19, 0.17, 0.16), vec3(0.06, 0.055, 0.065), sat((s.y - 40.0) / 480.0));
  shell += amb * 0.28 * exp(-max(rbox(s - mid, sc.zw * 0.5, 18.0), 0.0) * 0.12);
  shell += vec3(0.16) * fill(abs(d + 4.0) - 2.0) * sat(-box.y / 200.0) + vec3(0.05) * fill(abs(d + 14.0) - 1.0);
  col = mix(col, shell, fill(d));
  float be = rbox(s - mid, sc.zw * 0.5 + 9.0, 24.0);
  col = mix(col, vec3(0.006) + amb * 0.1 * sat((be + 10.0) / 10.0), fill(be));
  // chin: badge, power light, knobs
  if (abs(s.y - chin) < 18.0) {
    col = mix(col, vec3(0.02, 0.015, 0.03), fill(rbox(s - vec2(400.0, chin), vec2(128.0, 15.0), 5.0)));
    col = stamp(col, s, SIGN, vec2(400.0, chin), 232.0, 1.0);
    vec2 led = s - vec2(636.0, chin);
    col = mix(col, vec3(0.3, 1.0, 0.4), fill(length(led) - 4.0)); col += vec3(0.1, 0.8, 0.2) * exp(-length(led) * 0.18) * 0.45;
    for (int i = 0; i < 2; i++) {
      vec2 kn = s - vec2(130.0 + 36.0 * float(i), chin);
      col = mix(col, vec3(0.22) + vec3(0.25) * sat(-(kn.x + kn.y) / 14.0), fill(length(kn) - 10.0));
      col = mix(col, vec3(0.02), fill(rbox(kn - vec2(0.0, -5.0), vec2(1.4, 5.0), 1.0)));
    }
  }
  col = ticker(col, s, vec4(80.0, 571.0, 720.0, 596.0), mix(vec3(1.0, 0.95, 0.85), pal(s.x * 0.0008 - t * 0.1), 0.5));
  return col;
}
#endif

#if MODE == 2
// ---- 2: a cinema: curtains, the screen, rows of seats with a few heads
float head(vec2 p, float r) { return min(length(p) - r, rbox(p - vec2(0.0, r * 1.9), vec2(r * 1.7, r * 1.1), r)); }
vec3 framed(vec2 s, vec4 sc) {
  float t = T, k = beat();
  vec2 q = (s - sc.xy) / sc.zw, mid = sc.xy + sc.zw * 0.5;
  bool inside = q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0;
  vec3 col;
  float seatTop = 516.0;
  if (inside) {
    col = screen(q) * (1.06 - 0.22 * pow(length((q - 0.5) * vec2(1.3, 1.45)), 5.0));
  } else {
    vec3 amb = SURVEY.rgb;
    amb = mix(amb, vec3(0.3, 0.25, 0.4), 0.25);
    float away = max(rbox(s - mid, sc.zw * 0.5, 8.0), 0.0);
    col = vec3(0.012, 0.008, 0.02) + amb * exp(-away * 0.06) * 0.8;
    float x = abs(s.x - 400.0), side_ = sc.z * 0.5 + 10.0;
    if (x > side_ - 4.0 || s.y < sc.y - 8.0) {                         // velvet
      float wave = sin(s.x * 0.21 + 2.2 * sin(s.x * 0.05) + 0.7 * sin(s.y * 0.012 + t * 0.8) * sign(s.x - 400.0));
      float fold = 0.5 + 0.5 * wave;
      vec3 red = mix(vec3(0.11, 0.0, 0.025), vec3(0.72, 0.04, 0.09), fold * fold) * (0.75 + 0.25 * sin(s.x * 0.63));
      red *= 0.4 + amb * 1.3 * exp(-away * 0.014) + 0.45 * sat(1.0 - s.y / 600.0);
      float open_ = x - side_ + 14.0 * sat((s.y - 330.0) / 200.0) - 8.0 * sin(s.y * 0.006);
      float valance = s.y - (sc.y - 20.0) - 11.0 * abs(sin(s.x * 0.033));
      float cloth = max(fill(-open_), fill(valance));
      col = mix(col, red, cloth);
      col += vec3(1.0, 0.72, 0.25) * fill(abs(valance) - 2.0) * 0.8;
      // gold tie backs and footlights
      col = mix(col, vec3(1.0, 0.75, 0.3) * (0.7 + 0.3 * sin(s.x * 1.1)), fill(rbox(vec2(x - side_ - 36.0, s.y - 344.0 - (x - side_ - 36.0) * 0.25), vec2(34.0, 4.0), 3.0)));
    }
    float be = rbox(s - mid, sc.zw * 0.5, 2.0);
    col = mix(col, vec3(0.004), fill(be - 7.0));
    col += amb * fill(abs(be - 9.0) - 1.2) * 0.9;
  }
  // the audience: two rows of seat backs, silhouettes in the light of the screen
  if (s.y > seatTop - 34.0) {
    vec3 amb = SURVEY.rgb + vec3(0.06, 0.05, 0.1);
    if (!inside) col += amb * 0.28 * smoothstep(seatTop - 34.0, seatTop + 10.0, s.y) * sat(1.3 - abs(s.x - 400.0) / 360.0);
    for (int row = 0; row < 2; row++) {
      float r = float(row), w = 92.0 + 26.0 * r, y0 = 530.0 + 40.0 * r;
      float n = floor((s.x + 46.0 * r) / w), x = s.x + 46.0 * r - (n + 0.5) * w;
      float h = hash(vec2(n, r + 5.0));
      if (h > 0.5) {
        float bob = 2.0 * sin(t * (1.0 + h) + h * 20.0) - (h > 0.93 ? 6.0 * step(0.9, sin(t * 0.7 + h * 9.0)) : 0.0);
        float d = head(vec2(x - (h - 0.75) * 40.0, s.y - y0 + 9.0 - bob), 12.0 + 3.0 * r);
        col = mix(col, vec3(0.012, 0.008, 0.022) + amb * 0.07, fill(d));
        col += amb * fill(abs(d + 1.5) - 1.5) * 0.35 * step(s.y, y0 - 9.0 + bob);
      }
      float d = rbox(vec2(x, s.y - (y0 + 52.0)), vec2(w * 0.44, 52.0), 24.0);
      col = mix(col, (vec3(0.17, 0.012, 0.04) + amb * 0.1) * (1.0 - 0.5 * r) * (0.85 + 0.15 * sin(x * 0.2)), fill(d));
      col += (amb * 0.8 + vec3(0.25, 0.05, 0.08)) * fill(abs(d + 2.0) - 2.0) * smoothstep(y0 + 34.0, y0 + 4.0, s.y) * (1.0 - 0.3 * r);
    }
    col = ticker(col, s, vec4(100.0, 576.0, 700.0, 598.0), vec3(1.0, 0.8, 0.35));
  }
  return col;
}
#endif

#if MODE == 3
// ---- 3: the screen floating over a neon horizon
vec3 framed(vec2 s, vec4 sc) {
  float t = T, k = beat();
  vec2 q = (s - sc.xy) / sc.zw, mid = sc.xy + sc.zw * 0.5;
  if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) return screen(q) * 1.04;
  const float hz = 462.0;
  vec3 col;
  if (s.y < hz) {
    col = mix(vec3(0.015, 0.01, 0.07), vec3(0.32, 0.03, 0.3), pow(s.y / hz, 1.7));
    col = mix(col, vec3(1.0, 0.4, 0.2), pow(sat((s.y - 300.0) / 162.0), 3.0) * 0.75);
    vec2 cell = floor(s / 9.0);
    float st = hash(cell);
    col += vec3(step(0.975, st)) * sat(1.0 - length(fract(s / 9.0) - 0.5) * 3.0) * (0.6 + 0.4 * sin(t * 2.0 + st * 90.0)) * (1.0 - s.y / hz);
    // the striped sun, big behind the screen
    float sd = length(s - vec2(400.0, 420.0)) - 372.0;
    float stripe = step(0.34 * sat((s.y - 150.0) / 300.0), fract((s.y - t * 9.0) / 22.0));
    vec3 sun = mix(vec3(1.0, 0.92, 0.3), vec3(1.0, 0.1, 0.55), sat((s.y - 40.0) / 390.0));
    col = mix(col, sun, fill(sd) * stripe * 0.92);
    // mountains
    float mx = (s.x - 400.0) * 0.012;
    float ridge = hz - abs(s.x - 400.0) * 0.13 + 22.0 - 26.0 * abs(sin(mx * 1.7 + 0.6)) - 14.0 * abs(sin(mx * 4.3));
    ridge = min(ridge, hz);
    col = mix(col, vec3(0.05, 0.0, 0.11), fill(ridge - s.y));
    col += pal(0.55) * fill(abs(s.y - ridge) - 1.4) * 0.9;
  } else {
    float z = 130.0 / (s.y - hz + 3.0);
    vec2 g = vec2((s.x - 400.0) * z / 95.0, z * 2.2 + t * 2.2);
    vec2 w = vec2(1.6 * z / 95.0, z * z * 2.2 / 95.0);                 // line width that survives the distance
    vec2 l = smoothstep(w * 2.0 + 0.03, vec2(0.0), abs(fract(g) - 0.5));
    col = vec3(0.025, 0.0, 0.07) + pal(0.52) * max(l.x, l.y) * (0.75 + 0.45 * k) * sat((s.y - hz) / 30.0);
    col += vec3(1.0, 0.3, 0.5) * exp(-(s.y - hz) * 0.09) * 0.7;
    float ry = 1.0 - (s.y - sc.y - sc.w - 4.0) / 150.0, rx = q.x + 0.012 * sin(s.y * 0.35 + t * 3.0);
    if (rx > 0.0 && rx < 1.0 && ry > 0.0 && ry < 1.0) col = mix(col, video(vec2(rx, ry)), 0.42 * sat((ry - 0.3) * 1.6));
  }
  // the frame: chrome and two neon tubes, with a slow glow
  float be = rbox(s - mid, sc.zw * 0.5, 4.0);
  vec3 amb = SURVEY.rgb;
  col += (amb * 0.7 + pal(0.0) * 0.35) * exp(-max(be - 14.0, 0.0) * 0.06) * (0.6 + 0.4 * k);
  col = mix(col, vec3(0.02, 0.01, 0.05), fill(be - 14.0));
  float a = atan(s.y - mid.y, s.x - mid.x);
  col += pal(a / TAU + t * 0.12) * fill(abs(be - 9.0) - 2.6) * (1.0 + 0.35 * k);
  col += vec3(0.85, 0.9, 1.0) * fill(abs(be - 2.0) - 1.2);
  col = ticker(col, s, vec4(60.0, 566.0, 740.0, 594.0), vec3(1.0, 0.92, 0.55));
  return col;
}
#endif

#if MODE == 4
// ---- 4: close to an old beige monitor: the Amiga types to the room
vec3 framed(vec2 s, vec4 sc) {
  float t = T;
  vec2 q = (s - sc.xy) / sc.zw, mid = sc.xy + sc.zw * 0.5;
  vec2 b = q - 0.5;
  vec2 w = b * (1.0 + 0.012 * vec2(b.y * b.y, b.x * b.x) * 4.0) * 1.045 + 0.5;     // the text keeps off the edge
  float glass = rbox(s - mid, sc.zw * 0.5, 16.0);
  vec3 amb = SURVEY.rgb;
  if (glass < 0.0) {
    vec3 c = screen(w);
    if (w.x < 0.0 || w.x > 1.0 || w.y < 0.0 || w.y > 1.0) c = video(vec2(0.97, 0.97));   // beyond it: plain console blue
    vec3 around = 0.25 * (video(w + vec2(0.0045, 0.0)) + video(w - vec2(0.0045, 0.0))
                        + video(w + vec2(0.0, 0.0055)) + video(w - vec2(0.0, 0.0055)));
    if (w.x > 0.0 && w.x < 1.0 && w.y > 0.0 && w.y < 1.0) c = clamp(c + (c - around) * 0.9, 0.0, 1.0);                       // small letters, made crisper
    c *= 0.93 + 0.07 * sin(s.y * 2.1);
    c *= 1.1 - 0.5 * pow(length(b * vec2(1.25, 1.35)), 5.0);
    c += vec3(0.6, 0.7, 0.9) * 0.05 * smoothstep(0.22, 0.0, abs(q.x + q.y * 0.7 - 0.3)) * (1.0 - q.y);
    return c;
  }
  // the dark room behind
  vec3 col = vec3(0.012, 0.012, 0.03) + amb * exp(-max(rbox(s - vec2(400.0, 280.0), vec2(368.0, 278.0), 40.0), 0.0) * 0.03) * 0.8;
  // case
  float d = rbox(s - vec2(400.0, 280.0), vec2(364.0, 278.0), 30.0);
  vec3 beige = mix(vec3(0.66, 0.61, 0.49), vec3(0.34, 0.3, 0.24), sat((s.y - 10.0) / 540.0));
  beige *= 0.97 + 0.03 * hash(floor(s / 2.0));
  beige += vec3(0.2, 0.19, 0.16) * fill(abs(d + 4.0) - 2.5) * sat((280.0 - s.y) / 250.0);
  beige *= 1.0 - 0.25 * fill(abs(d + 1.0) - 1.5);
  beige = mix(beige, amb * 0.9, exp(-max(glass, 0.0) * 0.08) * 0.35);
  col = mix(col, beige, fill(d));
  float recess = rbox(s - mid, sc.zw * 0.5 + 22.0, 34.0);
  vec3 bev = mix(vec3(0.16, 0.14, 0.11), vec3(0.5, 0.46, 0.37), sat((s.y - mid.y) / 260.0 * 0.5 + 0.5));
  col = mix(col, bev, fill(recess));
  col = mix(col, vec3(0.008, 0.01, 0.015) + amb * 0.1, fill(glass - 5.0));
  // chin
  if (s.y > 514.0 && s.y < 556.0) {
    float x = abs(s.x - 400.0);
    if (x > 190.0 && x < 318.0) col = mix(col, col * 0.35, fill(abs(mod(s.x, 11.0) - 5.5) - 2.0) * fill(abs(s.y - 535.0) - 13.0));
    col = mix(col, vec3(0.05, 0.04, 0.07), fill(rbox(s - vec2(400.0, 535.0), vec2(130.0, 16.0), 4.0)));
    col = stamp(col, s, SIGN, vec2(400.0, 535.0), 240.0, 1.0);
    vec2 led = s - vec2(736.0, 535.0);
    col = mix(col, vec3(0.3, 1.0, 0.4) * (0.75 + 0.25 * step(0.0, sin(t * 3.0))), fill(length(led) - 5.0));
    col += vec3(0.1, 0.9, 0.2) * exp(-length(led) * 0.16) * 0.3;
  }
  // keys under the monitor, pressed by nobody
  if (s.y > 562.0) {
    float depth = (s.y - 562.0) / 38.0;
    vec2 k = vec2((s.x - 400.0) / (1.0 + depth * 0.12) / 33.0 + floor(depth * 2.2) * 0.35, depth * 2.2);
    vec2 id = floor(k), f = fract(k) - 0.5;
    float press = step(0.965, hash(id + floor(t * 7.0) * 13.0)) * step(2.4, t);
    vec3 key = vec3(0.5, 0.47, 0.39) * (1.0 - 0.3 * sat(f.y * 2.0)) + amb * 0.25;
    key = mix(key, vec3(0.9, 0.85, 0.6), press);
    vec3 board = vec3(0.07, 0.06, 0.06);
    if (abs(s.x - 400.0) < 330.0 * (1.0 + depth * 0.12)) board = mix(board, key, step(abs(f.x), 0.42) * step(abs(f.y), 0.38));
    else board = col * 0.3;
    col = board;
  }
  return col;
}
#endif

// Every pixel shows the title card, the frame, or a mix of both. They are chosen first and drawn once, at the end.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy, s = vec2(uv.x * 800.0, (1.0 - uv.y) * 600.0);
  float len = mando3 * 40.0, t = T, e = (t - len) / 1.3;
  readBands();
  vec4 sc = rect();
  vec2 at = s;                                         // the point of the title card this pixel shows
  float card = step(e, 0.0), frame = 1.0 - card;       // how much of each
  vec3 add = vec3(0.0);
  if (e > 0.0 && e < 1.0) {
#if MODE == 0 || MODE == 3                             // the title card flies into the screen
    float m = ease(e / 0.65), on = sat((e - 0.65) / 0.35);
    vec4 now = mix(vec4(0.0, 0.0, 800.0, 600.0), sc, m);
    vec2 q = (s - now.xy) / now.zw;
    if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) {
      at = cardAt(q, now); card = 1.0 - on; frame = step(0.001, on);
      add = vec3(0.6) * sin(on * 3.14159) * sat(1.0 - abs(q.y - 0.5) * 2.0);
    } else frame = sat(e * 3.0);
#elif MODE == 1                                        // an iris opens on the room
    float r = ease(e) * 560.0, d = length(s - vec2(400.0, 280.0));
    frame = step(d, r); card = 1.0 - frame;
    add = pal(0.1) * fill(abs(d - r) - 4.0) * (1.0 - e);
#elif MODE == 2                                        // the curtains meet, then part on the film
    float back = step(0.45, e);
    float gap = back > 0.5 ? ease((e - 0.45) / 0.55) * 440.0 : (1.0 - ease(e / 0.42)) * 440.0;
    float x = abs(s.x - 400.0) + 9.0 * sin(s.y * 0.03 + t * 5.0);
    frame = back; card = 1.0 - back;
    if (x >= gap) {
      float fold = 0.5 + 0.5 * sin((x - gap) * 0.13 + 2.0 * sin((x - gap) * 0.031));
      frame = 0.0; card = 0.0;
      add = mix(vec3(0.1, 0.0, 0.025), vec3(0.7, 0.04, 0.09), fold * fold) * (1.1 - 0.5 * s.y / 600.0)
          + vec3(1.0, 0.72, 0.25) * fill(abs(x - gap - 5.0) - 3.0);
    }
#else                                                  // a CRT switches off and on again as the monitor
    if (e < 0.35) {
      float h = max(1.0 - e / 0.3, 0.006), wide = e < 0.3 ? 1.0 : 1.0 - (e - 0.3) / 0.05;
      vec2 v = (s - vec2(400.0, 300.0)) / vec2(400.0 * max(wide, 0.01), 300.0 * h);
      frame = 0.0; card = step(max(abs(v.x), abs(v.y)), 1.0);
      at = v * vec2(400.0, 300.0) + vec2(400.0, 300.0); add = vec3(e * 2.5) * card;
    } else {
      float o = ease((e - 0.4) / 0.45);
      frame = sat((e - 0.35) * 3.0);
      vec2 q = (s - sc.xy) / sc.zw;
      if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) {
        float d = abs(q.y - 0.5) * 2.0;
        if (d >= o) frame = 0.0;
        add = vec3(0.5) * (1.0 - o) * step(d, o) + vec3(0.8, 0.9, 1.0) * exp(-abs(d - o) * 60.0) * (1.0 - o);
      }
    }
#endif
  }
  vec3 col = vec3(0.0);
  if (frame > 0.0) { readSurvey(); col = framed(s, sc) * frame; }
  if (card > 0.0) col = mix(col, opening(at, t, len), card);
  fragColor = vec4(col + add, 1.0);
}
