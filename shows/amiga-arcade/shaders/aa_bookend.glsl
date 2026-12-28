// Amiga Arcade: the opening (Insert Coin) and the end (Game Over) of the show.
// ch0 = the coin picture, ch1..ch3 = the three pictures of greetings.
// Mando: 1 = Beat
// Mando: 2 = Which (0 insert coin, 1 game over)
//! iChannel0 = textura:circuitos
//! iChannel1 = textura:circuitos
//! iChannel2 = textura:circuitos
//! iChannel3 = textura:circuitos
#define TAU 6.28318
#define T (float(iFrame) / 30.0)
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float sat(float x) { return clamp(x, 0.0, 1.0); }
float ease(float x) { x = sat(x); return x * x * (3.0 - 2.0 * x); }
float rbox(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float fill(float d) { return 1.0 - smoothstep(-0.8, 0.8, d); }
vec4 atlas(vec2 px) { return textureLod(iChannel0, vec2(px.x, 1024.0 - px.y) / 1024.0, 0.0); }
// a region (y0, height) of the coin picture, 1024 wide, centred on c and w wide
vec3 stamp(vec3 col, vec2 s, vec2 region, vec2 c, float w, float alpha) {
  vec2 v = (s - c) / vec2(w, w * region.y / 1024.0) + 0.5;
  if (v.x < 0.0 || v.y < 0.0 || v.x > 1.0 || v.y > 1.0) return col;
  vec4 a = atlas(vec2(v.x * 1024.0, region.x + v.y * region.y));
  return mix(col, a.rgb, a.a * alpha);
}
vec3 copper(vec3 col, float y, float centre, float h, float phase) {
  float d = (y - centre) / h;
  if (abs(d) >= 1.0) return col;
  float b = 1.0 - d * d;
  return pal(phase + d * 0.12) * (0.25 + 0.8 * b) + vec3(0.55) * b * b * b * b * b;
}
// the red and white ball every Amiga knows
vec3 boing(vec3 col, vec2 s, vec2 c, float R, float spin) {
  vec2 p = (s - c) / R;
  float l = length(p);
  if (l > 1.45) return col;
  vec2 shade = (s - c - vec2(30.0, 18.0)) / R;
  col *= 1.0 - 0.5 * fill((length(shade) - 1.0) * R);
  if (l > 1.02) return col;
  float z = sqrt(max(1.0 - l * l, 0.0));
  vec3 n = vec3(p.x, -p.y, z);
  n.xy = mat2(0.956, 0.292, -0.292, 0.956) * n.xy;                 // the axis leans
  float lon = atan(n.x, n.z) / 0.3927 + spin, lat = asin(clamp(n.y, -1.0, 1.0)) / 0.3927;
  float red = mod(floor(lon) + floor(lat), 2.0);
  vec3 b = mix(vec3(0.96), vec3(0.93, 0.07, 0.1), red) * (0.42 + 0.68 * sat(dot(n, vec3(-0.35, 0.45, 0.82))));
  return mix(col, b, fill((l - 1.0) * R));
}
vec3 stars(vec3 col, vec2 s, vec2 centre, float t, float speed_) {
  vec2 d = s - centre; float r = length(d), a = atan(d.y, d.x);
  float n = floor(a * 40.0), h = hash(vec2(n, 5.0)), z = fract(h * 7.0 + t * speed_ * (0.6 + h));
  return col + vec3(0.8, 0.85, 1.0) * smoothstep(3.0 + 14.0 * z, 0.0, abs(r - z * z * 620.0)) * step(0.4, h)
             * smoothstep(0.32, 0.05, abs(fract(a * 40.0) - 0.5)) * z;
}

vec3 coin(vec2 s) {
  float t = T, k = max(mando1 * mando1, sat(iBand1));
  const float hz = 400.0;
  vec3 col = mix(vec3(0.01, 0.008, 0.05), vec3(0.2, 0.02, 0.22), pow(sat(s.y / hz), 2.0));
  col = stars(col, s, vec2(400.0, hz), t, 0.14);
  if (s.y > hz) {                                              // the floor grid
    float z = 130.0 / (s.y - hz + 3.0);
    vec2 g = vec2((s.x - 400.0) * z / 95.0, z * 2.2 + t * 2.0);
    vec2 w = vec2(1.6 * z / 95.0, z * z * 2.2 / 95.0);
    vec2 l = smoothstep(w * 2.0 + 0.03, vec2(0.0), abs(fract(g) - 0.5));
    col = vec3(0.03, 0.0, 0.08) + pal(0.52) * max(l.x, l.y) * (0.7 + 0.5 * k) * sat((s.y - hz) / 30.0);
    col += vec3(1.0, 0.3, 0.55) * exp(-(s.y - hz) * 0.07) * 0.8;
  } else {                                                     // the grid of the Boing demo on the sky
    vec2 g = abs(fract((s - vec2(400.0, 20.0)) / 44.0) - 0.5);
    col += vec3(0.55, 0.12, 0.75) * smoothstep(0.46, 0.5, max(g.x, g.y)) * 0.22 * smoothstep(30.0, 200.0, s.y);
  }
  // copper bars weaving behind the title
  for (int i = 0; i < 5; i++) {
    float f = float(i);
    col = copper(col, s.y, 205.0 + 160.0 * sin(t * 1.15 + f * 0.42), 7.0, f * 0.11 + t * 0.04);
  }
  // the name
  float land = sat((t - 0.5) / 0.6), z_ = mix(2.6, 1.0, 1.0 - pow(1.0 - land, 3.0)) + 0.025 * k;
  vec2 q = (s - vec2(400.0, 205.0)) / z_;
  q.y += 8.0 * sin(q.x * 0.012 - t * 2.6);
  vec2 v = q / vec2(760.0, 380.0) + 0.5;
  if (v.x > 0.0 && v.y > 0.0 && v.x < 1.0 && v.y < 1.0) {
    vec4 a = atlas(v * vec2(1024.0, 512.0));
    float shine = smoothstep(0.05, 0.0, abs(fract(v.x * 0.5 + v.y * 0.22 - t * 0.3) - 0.5));
    col = mix(col, a.rgb * (1.0 + 0.5 * shine) + 0.18 * shine, a.a * sat((t - 0.5) / 0.3));
  }
  // the ball bounces from wall to wall in front of the letters
  float bx = 105.0 + abs(mod(t * 118.0 + 80.0, 1180.0) - 590.0);
  float hop = abs(sin(t * 2.1 + 0.5));
  col = boing(col, s, vec2(bx, 478.0 - hop * 330.0), 66.0, t * 4.0 * (mod(t * 118.0 + 80.0, 1180.0) > 590.0 ? 1.0 : -1.0));
  col *= 1.0 - 0.72 * exp(-pow((s.y - 482.0) / 64.0, 4.0)) * sat((t - 1.6) * 2.0);      // so that the two lines read
  col = stamp(col, s, vec2(512.0, 128.0), vec2(400.0, 448.0), 500.0 + 16.0 * k, sat((t - 1.6) * 3.0) * (0.82 + 0.18 * sin(t * 5.0)));
  col = stamp(col, s, vec2(640.0, 120.0), vec2(400.0 + 900.0 * pow(1.0 - sat((t - 2.4) / 0.9), 3.0), 516.0), 700.0, step(2.4, t));
  // coins drop into the slot
  float c = fract(t / 3.2), y = mix(372.0, 452.0, c * c * 4.0);
  vec2 cp = s - vec2(722.0, y);
  if (c < 0.5) {
    float squash = max(abs(cos(t * 9.0)), 0.18), l = length(cp * vec2(1.0 / squash, 1.0));
    col = mix(col, vec3(1.0, 0.78, 0.2) * (1.0 + 0.3 * sat(-(cp.x + cp.y) / 20.0)) - vec3(0.25, 0.2, 0.05) * fill(abs(l - 11.0) - 1.5), fill(l - 17.0) * step(s.y, 451.0));
  }
  col = mix(col, vec3(0.75, 0.7, 0.8), fill(rbox(s - vec2(722.0, 458.0), vec2(36.0, 11.0), 5.0)));
  col = mix(col, vec3(0.0), fill(rbox(s - vec2(722.0, 453.0), vec2(24.0, 3.0), 2.0)));
  col += vec3(1.0, 0.7, 0.2) * exp(-abs(c - 0.5) * 24.0) * exp(-length(s - vec2(722.0, 453.0)) * 0.05) * 0.8;
  // the moving label
  if (s.y > 566.0 && s.y < 594.0) {
    float vy = (s.y - 566.0) / 28.0, x = mod(s.x * 64.0 / 28.0 + t * 120.0, 2048.0);
    vec4 a = atlas(vec2(mod(x, 1024.0), 888.0 + floor(x / 1024.0) * 64.0 + vy * 64.0));
    col = mix(col, mix(vec3(0.02, 0.0, 0.05), mix(vec3(1.0), pal(s.x * 0.001 - t * 0.1), 0.6), a.r), a.a);
  }
  return col * sat(t / 0.5);
}

vec3 over(vec2 s) {
  float t = T, k = max(mando1 * mando1, sat(iBand1));
  vec3 col = mix(vec3(0.008, 0.006, 0.035), vec3(0.09, 0.008, 0.11), s.y / 600.0);
  col = stars(col, s, vec2(400.0, 300.0), t, 0.16);
  col = stars(col, s, vec2(400.0, 300.0), t + 7.3, 0.07);
  for (int i = 0; i < 3; i++) {
    float f = float(i);
    col = copper(col, s.y, 576.0 + 12.0 * sin(t * 1.9 + f * 0.9), 6.0, f * 0.13 + t * 0.05);
  }
  col = boing(col, s, vec2(74.0 + 8.0 * sin(t), 520.0 - 250.0 * abs(sin(t * 1.9))), 42.0, t * 4.0);
  col = boing(col, s, vec2(726.0 - 8.0 * sin(t), 520.0 - 250.0 * abs(sin(t * 1.9 + 1.57))), 42.0, -t * 4.0);
  // the greetings climb: three pictures one under the other, drawn 680 wide
  const float wide = 680.0, scale = wide / 1024.0;
  float up = min((t - 2.6) * 122.0 - 500.0, 1620.0);
  float x = (s.x - 400.0) / wide + 0.5, y = (s.y - 40.0 + up) / scale;
  x += 0.006 * sin(s.y * 0.03 - t * 3.0);
  if (x > 0.0 && x < 1.0 && y > 0.0 && y < 3071.0) {
    float page = floor(y / 1024.0);
    vec2 v = vec2(x, 1.0 - fract(y / 1024.0));
    vec4 a = page < 0.5 ? textureLod(iChannel1, v, 0.0) : page < 1.5 ? textureLod(iChannel2, v, 0.0) : textureLod(iChannel3, v, 0.0);
    col = mix(col, a.rgb, a.a * smoothstep(70.0, 190.0, s.y) * smoothstep(600.0, 540.0, s.y));
  }
  // GAME OVER slams in the middle, then stays at the top
  float go = ease((t - 2.4) / 0.9);
  float big = mix(mix(2.4, 1.0, 1.0 - pow(1.0 - sat(t / 0.7), 3.0)), 0.5, go);
  vec2 c = vec2(400.0, mix(300.0, 58.0, go) + 5.0 * sin(t * 2.0));
  col = stamp(col, s, vec2(760.0, 128.0), c, 800.0 * big + 14.0 * k, sat(t / 0.3));
  return col * sat(t / 0.4);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy, s = vec2(uv.x * 800.0, (1.0 - uv.y) * 600.0);
  fragColor = vec4(mando2 < 0.5 ? coin(s) : over(s), 1.0);
}
