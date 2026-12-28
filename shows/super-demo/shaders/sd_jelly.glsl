// The abyss: glass jellyfish pulsing in shafts of light, with drifting plankton.
// Mando: 1 = Beat
// Mando: 4 = Progress
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, px = 2.0 / iResolution.y;
  vec3 c = mix(vec3(0.004, 0.008, 0.035), vec3(0.02, 0.12, 0.2), smoothstep(-1.0, 1.0, p.y));
  float s = p.x * 2.3 - p.y * 0.55;
  c += vec3(0.08, 0.3, 0.38) * pow(0.5 + 0.25 * sin(s * 3.1 + t * 0.5) + 0.25 * sin(s * 7.3 - t * 0.33), 3.0) * smoothstep(-0.7, 1.1, p.y);
  for (int i = 0; i < 2; i++) {
    float f = float(i), sc = 17.0 - 8.0 * f;
    vec2 g = p * sc + vec2(sin(t * 0.3 + p.y * 2.0) * 0.6, -t * (0.35 + 0.25 * f)); vec2 id = floor(g);
    float h = hash(id + f * 19.0);
    vec2 o = vec2(hash(id + 2.0), hash(id + 5.0)) * 0.6 + 0.2;
    c += vec3(0.4, 0.9, 1.0) * step(0.8, h) * smoothstep(0.14, 0.02, length(fract(g) - o)) * (0.25 + 0.25 * sin(t * 2.0 + h * 40.0));
  }
  for (int i = 0; i < 4; i++) {
    float f = float(i);
    float size = i == 0 ? 0.47 : i == 1 ? 0.31 : i == 2 ? 0.24 : 0.14;
    vec2 home = i == 0 ? vec2(-0.62, 0.2) : i == 1 ? vec2(0.76, -0.02) : i == 2 ? vec2(0.12, 0.52) : vec2(0.05, -0.42);
    float beat = t * 1.6 + f * 1.9, push = pow(0.5 + 0.5 * sin(beat), 2.0);
    vec2 q = p - home - vec2(0.11 * sin(t * 0.23 + f * 3.0), 0.13 * sin(t * 0.31 + f) + 0.035 * sin(beat - 0.8));
    if (abs(q.x) > size * 1.7 || q.y > size * 1.3 || q.y < -size * 4.2) continue;
    vec3 col = pal(0.12 * f + 0.02 * sin(t * 0.2));
    float wd = size * (1.0 - 0.2 * push), ht = size * (0.75 + 0.22 * push);
    float lip = -0.06 * size + 0.07 * size * sin(q.x / wd * 14.0 + t * 3.0) * (1.0 - abs(q.x) / wd);
    float e = length(q / vec2(wd, ht));
    if (q.y > lip) {
      float inside = smoothstep(1.0 + px * 4.0, 1.0 - px * 4.0, e);
      float rim = exp(-abs(e - 0.96) * 16.0);
      float rib = 0.5 + 0.5 * cos(atan(q.x, q.y + 0.02) * 17.0);
      c = mix(c, c * 0.5 + col * (0.1 + 0.4 * e * e + 0.16 * rib * e), inside * 0.82);
      c += col * rim * inside * 0.85 + col * exp(-max(e - 1.0, 0.0) * 6.0) * 0.14 * step(1.0, e);
      vec2 core = (q - vec2(0.0, ht * 0.42)) / size;
      c += mix(col, vec3(1.0, 0.65, 0.9), 0.6) * exp(-dot(core, core) * 22.0) * (0.5 + 0.35 * push);
    }
    c += col * exp(-abs(q.y - lip) / (0.03 * size)) * smoothstep(1.0, 0.85, abs(q.x) / wd) * 0.45;
    float below = -q.y / size;
    if (below > 0.0) {
      float spread = 1.0 + 0.18 * below * (1.0 - push);
      float x = q.x / (wd * 0.92 * spread) + 0.11 * sin(below * 3.2 - t * 2.4 + f) * min(below, 1.0) + 0.05 * sin(below * 7.0 - t * 3.6);
      if (abs(x) < 1.0) {
        float idx = floor((x * 0.5 + 0.5) * 7.0), in_ = (fract((x * 0.5 + 0.5) * 7.0) - 0.5) / 3.5 * wd;
        float length_ = 2.1 + 1.8 * hash(vec2(idx, f));
        float fade = smoothstep(length_, length_ * 0.25, below);
        c += col * exp(-abs(in_ + 0.008 * sin(below * 19.0 + idx * 3.0 - t * 4.0)) / (0.0045 + 0.004 * fade)) * fade * 0.75;
      }
      float arm = q.x / (wd * 0.3) + 0.45 * sin(below * 4.5 - t * 2.0 + f);
      c += mix(col, vec3(1.0, 0.5, 0.85), 0.55) * exp(-abs(abs(arm) - 0.35) * 5.0) * smoothstep(2.0, 0.1, below) * (0.3 + 0.18 * sin(below * 26.0 + arm * 6.0));
    }
  }
  fragColor = vec4(c, 1.0);
}
