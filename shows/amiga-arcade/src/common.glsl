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
