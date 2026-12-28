// The quiet part: aurora curtains, a moon, dark ridges and their reflection in still water.
// Mando: 3 = Light
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 15.36), 0.0, 1.0)
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + 1.0), f.x), f.y); }
vec3 sky(vec2 p, float t) {
  float h = p.y + 0.34;
  vec3 c = mix(vec3(0.03, 0.16, 0.2), vec3(0.008, 0.012, 0.06), smoothstep(0.0, 1.1, h));
  vec2 g = p * 30.0; float s = hash(floor(g));
  c += vec3(0.75, 0.85, 1.0) * step(0.95, s) * smoothstep(0.15, 0.02, length(fract(g) - 0.5)) * (0.55 + 0.45 * sin(t * 1.3 + s * 60.0));
  for (int i = 0; i < 3; i++) {
    float f = float(i);
    float base = 0.02 + 0.2 * f + 0.17 * sin(p.x * (1.5 - 0.3 * f) + t * (0.13 + 0.05 * f) + f * 2.3) + 0.22 * (noise(vec2(p.x * 1.4 - t * 0.09, f * 7.0)) - 0.5);
    float d = p.y - base;
    float fall = d > 0.0 ? exp(-d * (4.2 - f * 0.6)) : exp(d * 34.0);
    float rays = noise(vec2(p.x * (17.0 + 7.0 * f) + sin(p.y * 2.0 + t * 0.4) * 1.5 + t * 0.35, f * 3.0));
    vec3 col = mix(vec3(0.05, 1.0, 0.62), vec3(0.45, 0.25, 1.0), clamp(d * 1.9 + f * 0.18, 0.0, 1.0));
    c += col * fall * (0.22 + 0.78 * rays * rays) * (0.62 - 0.12 * f) * mando3 * 1.5;
  }
  vec2 m = p - vec2(0.86, 0.62); float md = length(m);
  c = mix(c, vec3(0.93, 0.97, 0.92) * (0.82 + 0.18 * noise(m * 17.0)), smoothstep(0.145, 0.135, md));
  c += vec3(0.4, 0.6, 0.65) * exp(-max(md - 0.14, 0.0) * 9.0) * 0.28;
  float x = p.x * 1.7 + 3.0, ridge = -0.34 + (noise(vec2(x, 0.0)) * 0.3 + noise(vec2(x * 3.1, 2.0)) * 0.09) * smoothstep(0.1, 1.1, abs(p.x));
  c = mix(c, vec3(0.006, 0.02, 0.04), smoothstep(0.006, -0.006, p.y - ridge));
  return c;
}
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
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, hz = -0.34;
  vec3 c;
  if (p.y > hz) c = sky(p, t);
  else {
    float d = hz - p.y, w = sin(d * 90.0 / (0.25 + d) - t * 2.2 + sin(p.x * 3.0 + t * 0.7) * 2.0);
    vec2 q = vec2(p.x + w * 0.02 * (0.2 + d * 2.0), hz + d * 1.05 + w * 0.012 * d);
    c = sky(q, t) * vec3(0.5, 0.65, 0.75) * (0.85 + 0.15 * w);
    float glint = noise(vec2(p.x * 14.0, d * 75.0 - t * 1.4));
    c += vec3(0.6, 0.95, 0.9) * smoothstep(0.68, 0.95, glint) * exp(-abs(p.x - 0.86) * 5.0) * 0.6;
  }
  c += vec3(0.1, 0.5, 0.5) * exp(-abs(p.y - hz) * 45.0) * 0.3;
  c = title(c, iChannel0, fragCoord / iResolution.xy, PROGRESS * 15.36 - 3.84, 9.6, 0.9, 0.1, 1.1, 2.0, 2.0, vec2(0.5));
  fragColor = vec4(c * smoothstep(0.0, 0.12, PROGRESS + 0.04), 1.0);
}
