// Three giant twisters, square bars turned a little more on every line, the classic done big.
// Mando: 1 = Beat
// Mando: 2 = Twist
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 15.36), 0.0, 1.0)
#define TAU 6.28318
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
// A title picture that lands from close up and creeps on: secs since it appeared, len it stays.
vec3 title(vec3 c, sampler2D tex, vec2 uv, float secs, float len, float big, float land, float drift, float fin, float fout, vec2 at) {
  if (secs <= 0.0 || secs >= len) return c;
  float s = secs < land ? mix(big, 0.97, smoothstep(0.0, land, secs)) : mix(0.97, drift, smoothstep(land, len, secs));
  vec2 v = (uv - at) / s + 0.5;
  if (v.x < 0.0 || v.y < 0.0 || v.x > 1.0 || v.y > 1.0) return c;
  vec4 w = textureLod(tex, v, 0.0);
  return mix(c, w.rgb, w.a * clamp(secs / fin, 0.0, 1.0) * clamp((len - secs) / fout, 0.0, 1.0));
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1;
  float px = 2.0 / iResolution.y;
  float bars = 0.5 + 0.5 * sin(p.y * 14.0 - t * 3.0 + sin(p.x * 2.0 + t) * 2.0);
  vec3 c = vec3(0.012, 0.004, 0.03) + pal(0.62 + p.y * 0.1) * bars * bars * bars * 0.2 * (1.0 - 0.3 * abs(p.x));
  float solid = 0.5 + 0.3 * bars * bars;
  for (int i = 0; i < 3; i++) {
    float f = i == 0 ? 0.0 : (i == 1 ? 2.0 : 1.0);                // the centre one is drawn last, on top
    float cx = (f - 1.0) * 0.84 + 0.07 * sin(t * 1.1 + p.y * 1.7 + f * 2.0);
    float w = (f == 1.0 ? 0.43 : 0.3) * (1.0 + 0.07 * k);
    float x = p.x - cx;
    if (abs(x) > w * 1.45) continue;
    float a = t * (1.4 + 0.25 * f) + sin(t * 0.8 + p.y * 1.3 + f) * (0.6 + 2.2 * mando2) + p.y * (f == 1.0 ? 1.1 : -0.8);
    c *= 1.0 - 0.6 * smoothstep(w * 1.45, w * 0.8, abs(x));
    for (int s = 0; s < 4; s++) {
      float a0 = a + float(s) * 1.5708, x0 = sin(a0) * w, x1 = sin(a0 + 1.5708) * w;
      if (x1 > x0 && x >= x0 - px && x < x1) {
        float u = clamp((x - x0) / (x1 - x0), 0.0, 1.0), light = 0.22 + 0.95 * (x1 - x0) / (1.4142 * w);
        float v = p.y * 6.0 + t * 1.6 * (f == 1.0 ? -1.0 : 1.0);
        float chk = mod(floor(u * 3.0) + floor(v), 2.0);
        vec3 col = pal(float(s) * 0.21 + f * 0.11 + 0.04 * floor(v));
        col *= light * (0.72 + 0.28 * chk);
        col += vec3(1.0) * pow(light, 8.0) * 0.18 * smoothstep(0.35, 0.0, abs(u - 0.3));
        float edge = min(u, 1.0 - u) * (x1 - x0);
        col = mix(vec3(1.0, 0.97, 0.9), col, smoothstep(px * 0.5, px * 2.5, edge));
        c = col; solid = 1.0;
      }
    }
  }
  float secs = PROGRESS * 15.36 - 7.68;
  if (secs > 0.0) {
    vec4 w = textureLod(iChannel0, fragCoord / iResolution.xy, 0.0);                      // only to know where it covers
    c = title(c, iChannel0, fragCoord / iResolution.xy, secs, 7.68, 1.8, 0.34, 1.0, 0.16, 0.3, vec2(0.5));
    solid = max(solid, w.a * clamp(secs / 0.16, 0.0, 1.0));
  }
  fragColor = vec4(c, solid);
}
