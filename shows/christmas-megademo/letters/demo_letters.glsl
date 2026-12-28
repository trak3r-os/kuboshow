//! iChannel0 = textura:circuitos
// Amiga style letters over a transparent background. ch0 = an atlas made by letters.py
// Mando: 1 = Logo (0 none, .2 first, .4 second, .6 third, .8 first and second, 1 first small on top)
// Mando: 2 = Scroller wave (0 no scroller)
// Mando: 3 = Copper bars
// Mando: 4 = Snow
// With no logo, Logo from 0 to .1 moves the scroller up
vec4 px(vec2 p) { return textureLod(iChannel0, vec2(p.x, 1024.0 - p.y) / 1024.0, 0.0); }
float h1(float n) { return fract(sin(n * 91.345) * 4758.545); }
vec4 over(vec4 a, vec4 b) { return vec4(mix(b.rgb, a.rgb, a.a), a.a + b.a * (1.0 - a.a)); }
vec4 logo(vec2 p, float row, float cy, float s) {
  float t = iTime; s *= 1.0 + 0.035 * sin(t * 3.1 + row);
  vec2 q = (p - vec2(200.0 + sin(p.y * 0.055 + t * 2.4 + row) * 6.0, cy + sin(t * 1.4 + row * 2.0) * 6.0)) / s;
  if (abs(q.x) > 199.0 || abs(q.y) > 49.0) return vec4(0.0);
  vec4 c = px((q + vec2(200.0, 50.0)) * 2.56 + vec2(0.0, 256.0 * (row + 1.0)));
  c.rgb += smoothstep(0.93, 1.0, sin((q.x + q.y * 0.6) * 0.011 - t * 1.6)) * 0.7 * step(0.3, max(c.r, c.b));
  return c;
}
vec4 letters(vec2 p) {  // every letter rides a wave that runs against the text, so it hops and swings while it passes
  float x = (p.x + iTime * 120.0 - 400.0) / 1.25, cell = floor(x / 30.0);
  if (cell < 0.0) return vec4(0.0);
  float a = (cell * 30.0 * 1.25 - iTime * 120.0) * 0.021 - iTime * 4.2, i = mod(cell, 256.0), r = cos(a) * 0.38 * mando2;
  vec2 q = vec2(x - (cell + 0.5) * 30.0, (p.y - 248.0 + (mando1 < 0.1 ? mando1 * 2280.0 : 0.0) - sin(a) * 46.0 * mando2) / 1.25);
  q = mat2(cos(r), sin(r), -sin(r), cos(r)) * q;
  if (abs(q.x) > 15.4 || abs(q.y) > 15.5) return vec4(0.0);
  return px(vec2(mod(i, 32.0) * 32.0 + 16.0 + q.x, floor(i / 32.0) * 32.0 + 16.0 + q.y));
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = fragCoord / iResolution.xy * vec2(400.0, 300.0); p.y = 300.0 - p.y;
  float t = iTime; vec4 c = vec4(0.0);
  if (mando3 > 0.02) for (int i = 0; i < 5; i++) {
    float a = t * 1.7 + float(i) * 0.55, d = abs(p.y - (254.0 + sin(a) * 30.0)) / 7.0;
    if (d < 1.0) {
      vec3 k = 0.5 + 0.5 * cos(6.283 * (hue + float(i) * 0.19 + vec3(0.0, 0.33, 0.67)));
      c = over(vec4(mix(k * (1.0 - d * 0.85), vec3(1.0), pow(1.0 - d, 6.0)), mando3), c);
    }
  }
  if (mando2 > 0.02) {
    vec4 s = letters(p - vec2(4.0, 4.0)); s.a = max(s.a, letters(p + vec2(2.0, 2.0)).a); c = over(vec4(0.0, 0.0, 0.03, s.a * 0.85), c);
    s = letters(p); float g = p.y * 0.022 - t * 0.35 + p.x * 0.0016;
    vec3 k = 0.72 + 0.28 * cos(6.283 * (hue + g + vec3(0.0, 0.33, 0.67)));
    c = over(vec4(s.r > 0.9 ? mix(k, vec3(1.0), 0.8) : k * (0.35 + s.r), s.a), c);
  }
  if (mando1 > 0.9) c = over(logo(p, 0.0, 46.0, 0.66), c);
  else if (mando1 > 0.7) { c = over(logo(p, 0.0, 66.0, 0.84), c); c = over(logo(p, 1.0, 158.0, 0.84), c); }
  else if (mando1 > 0.1) c = over(logo(p, floor(mando1 * 5.0 + 0.5) - 1.0, 96.0, 0.94), c);
  if (mando4 > 0.02) for (int i = 0; i < 3; i++) {
    float f = float(i), z = 1.0 + f * 0.8, w = 34.0 / z * 1.6;
    vec2 q = p + vec2(sin(t * 0.7 + f * 2.0 + p.y * 0.02) * 9.0, -t * (62.0 / z)); vec2 g = floor(q / w);
    float r = h1(g.x * 1.7 + g.y * 57.3 + f * 13.1);
    if (r < mando4) {
      vec2 o = vec2(h1(r * 71.0), h1(r * 37.0)) * (w - 8.0) + 4.0; float d = length(q - g * w - o);
      c = over(vec4(vec3(0.95, 0.98, 1.0) * (1.0 - f * 0.12), smoothstep(3.4 / z + 0.7, 3.4 / z - 0.7, d)), c);
    }
  }
  fragColor = c;
}
