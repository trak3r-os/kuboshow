// Amiga Arcade: a wall of sixteen CRTs, each with another program; every so often they make one picture.
// ch0, ch1 = the two atlases of clips (2 x 2 each), ch2 = the coin picture (its moving label).
// Mando: 1 = Beat
//! iChannel0 = textura:circuitos
//! iChannel1 = textura:circuitos
//! iChannel2 = textura:circuitos
#define TAU 6.28318
#define T (float(iFrame) / 30.0)
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float sat(float x) { return clamp(x, 0.0, 1.0); }
float ease(float x) { x = sat(x); return x * x * (3.0 - 2.0 * x); }
float rbox(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float fill(float d, float soft) { return 1.0 - smoothstep(-soft, soft, d); }
// program c (0..7) at q = 0..1, y down
vec3 clipAt(int c, vec2 q) {
  vec2 cell = vec2(float(c - c / 2 * 2), float(c / 2 - c / 4 * 2));
  q = clamp(q, 0.008, 0.992);
  vec2 v = vec2((cell.x + q.x) * 0.5, 1.0 - (cell.y + q.y) * 0.5);
  return c < 4 ? textureLod(iChannel0, v, 0.0).rgb : textureLod(iChannel1, v, 0.0).rgb;
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy, s = vec2(uv.x * 800.0, (1.0 - uv.y) * 600.0);
  float t = T, k = max(mando1 * mando1, sat(iBand1));
  // the camera: 6.5 s wandering over the wall, 5.5 s standing back for the one big picture
  float round_ = floor(t / 12.0), ph = t - round_ * 12.0;
  float near = sin(3.14159 * sat(ph / 6.7));
  near = smoothstep(0.0, 0.8, near);
  float zoom = 1.0 + 1.05 * near;
  vec2 from = vec2(230.0 + 340.0 * step(0.5, fract(round_ * 0.5)), 190.0), to = vec2(800.0 - from.x, 410.0);
  vec2 cam = mix(vec2(400.0, 300.0), mix(from, to, ease((ph - 0.8) / 5.0)), near);
  float roll = 0.045 * near * sin(t * 0.6);
  vec2 d = mat2(cos(roll), sin(roll), -sin(roll), cos(roll)) * (s - vec2(400.0, 300.0));
  vec2 w = cam + d / zoom;
  float soft = 0.9 / zoom;
  vec2 id = floor(w / vec2(200.0, 150.0)), p = w - (id + 0.5) * vec2(200.0, 150.0);
  vec3 col = vec3(0.012, 0.008, 0.03) + pal(0.6) * 0.05 * (0.5 + 0.5 * sin(w.x * 0.02 + w.y * 0.013 - t));
  if (id.x >= 0.0 && id.x < 4.0 && id.y >= 0.0 && id.y < 4.0) {
    float n = id.x + id.y * 4.0, h = hash(id + 2.0);
    float delay = (id.x + id.y) * 0.09;
    float in_ = sat((ph - 6.7 - delay) / 0.55), out_ = sat((ph - 11.0 - delay * 0.55) / 0.5);
    bool big = in_ > 0.5 && out_ < 0.5;
    float flip = max(abs(cos(3.14159 * (out_ > 0.0 ? out_ : in_))), 0.02);
    float bigness = ease(in_ * 2.0 - 1.0) * (1.0 - ease(out_ * 2.0));
    p.x /= flip;
    int c = int(mod(id.x + id.y * 3.0, 8.0));
    // case: beige, grey, black or wood
    vec3 shell = h < 0.3 ? vec3(0.55, 0.5, 0.39) : h < 0.55 ? vec3(0.2, 0.2, 0.23) : h < 0.8 ? vec3(0.07, 0.065, 0.08) : vec3(0.24, 0.11, 0.05);
    vec3 amb = clipAt(c, vec2(0.5, 0.45)) * 0.6 + clipAt(c, vec2(0.25, 0.7)) * 0.4;
    float cd = rbox(p, vec2(96.0, 71.0), 11.0);
    vec3 cas = shell * (0.75 - p.y * 0.0035) + amb * 0.16;
    cas += vec3(0.14) * fill(abs(cd + 2.0) - 1.2, soft) * sat(-p.y / 50.0);
    cas = mix(cas, shell * 0.7, bigness * 0.6);
    col = mix(col, cas, fill(cd, soft) * step(abs(p.x), 100.0));
    vec2 half_ = mix(vec2(84.0, 63.0), vec2(100.0, 75.0), bigness);
    vec2 sp = p - vec2(0.0, -4.0 * (1.0 - bigness));
    float sd = rbox(sp, half_, mix(10.0, 0.5, bigness));
    col = mix(col, vec3(0.006), fill(sd - 3.0 * (1.0 - bigness), soft));
    if (sd < 0.0) {
      vec2 q = sp / half_ * 0.5 + 0.5;
      vec3 pic;
      if (big) {                                        // this set shows its piece of one program
        int big_ = int(mod(round_ * 3.0 + 1.0, 8.0));
        pic = clipAt(big_, (id * vec2(200.0, 150.0) + sp + vec2(100.0, 75.0)) / vec2(800.0, 600.0));
      } else {
        vec2 b = q - 0.5;
        pic = clipAt(c, 0.5 + b * (1.0 + 0.09 * dot(b, b)));
        pic *= 1.08 - 0.55 * pow(length(b * vec2(1.3, 1.4)), 4.0);
      }
      pic *= 0.92 + 0.08 * sin(w.y * 2.2);
      pic += vec3(0.6, 0.7, 0.9) * 0.05 * smoothstep(0.25, 0.0, abs(q.x + q.y * 0.6 - 0.35)) * (1.0 - q.y);
      // power on: a line that opens
      float on = sat((t - 0.15 - h * 1.5) / 0.45);
      float open_ = ease(on);
      if (abs(q.y - 0.5) * 2.0 > open_) pic = vec3(0.0);
      pic += vec3(0.8, 0.9, 1.0) * exp(-abs(abs(q.y - 0.5) * 2.0 - open_) * 40.0) * (1.0 - open_) * step(0.001, on);
      col = mix(col, pic, fill(sd, soft));
    } else {
      col += amb * exp(-max(sd, 0.0) * 0.18) * 0.35 * fill(cd, soft);
    }
    vec2 led = p - vec2(76.0, 64.0);
    col = mix(col, step(0.08, fract(h * 7.0)) > 0.0 ? vec3(0.2, 1.0, 0.4) : vec3(1.0, 0.3, 0.2), fill(length(led) - 2.6, soft) * (1.0 - bigness));
    col = mix(col, vec3(0.45, 0.43, 0.4) * shell * 2.0 + 0.1, fill(rbox(p - vec2(-52.0, 64.0), vec2(20.0, 2.5), 1.0), soft) * (1.0 - bigness));
  }
  // a band of light crossing the wall with the beat
  col += pal(w.x * 0.001 - t * 0.1) * 0.06 * k;
  col *= 1.0 - 0.28 * pow(length((s - vec2(400.0, 300.0)) / vec2(560.0, 440.0)), 3.0);
  // the moving label
  if (s.y > 567.0 && s.y < 597.0) {
    float v = (s.y - 567.0) / 30.0, x = mod(s.x * 64.0 / 30.0 + t * 110.0, 2048.0);
    vec4 a = textureLod(iChannel2, vec2(mod(x, 1024.0), 1024.0 - (888.0 + floor(x / 1024.0) * 64.0 + v * 64.0)) / 1024.0, 0.0);
    col *= 0.3 + 0.7 * smoothstep(0.0, 6.0, min(s.y - 567.0, 597.0 - s.y)) * 0.0 + 0.0;
    col = mix(col, mix(vec3(0.02, 0.0, 0.05), pal(s.x * 0.001 - t * 0.12) * 1.25, a.r), a.a);
  }
  fragColor = vec4(col, 1.0);
}
