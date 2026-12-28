// Cold open: a spark in the dark, a copper horizon, a spiral of dust, then light behind the logo.
// Mando: 1 = Beat
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 15.36), 0.0, 1.0)
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(float x) { float i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f); return mix(hash(vec2(i, 7.0)), hash(vec2(i + 1.0, 7.0)), f); }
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
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, pr = PROGRESS, k = mando1 * mando1;
  float r = length(p), a = atan(p.y, p.x);
  float wake = smoothstep(0.0, 0.3, pr), rise = smoothstep(0.3, 0.62, pr), full = smoothstep(0.55, 0.85, pr);
  vec3 copper = vec3(1.0, 0.46, 0.12), amber = vec3(1.0, 0.78, 0.35), deep = vec3(0.02, 0.035, 0.11);
  vec3 c = deep * wake * (1.2 - 0.5 * r) + vec3(0.14, 0.04, 0.10) * rise * exp(-2.2 * abs(p.y + 0.55));
  // fan of light from behind the centre
  float fan = noise(a * 9.0 + t * 0.55) * noise(a * 23.0 - t * 0.9);
  c += mix(copper, vec3(0.2, 0.45, 1.0), smoothstep(0.1, 1.3, r)) * fan * fan * exp(-0.9 * r) * full * 3.0 + copper * fan * exp(-1.6 * r) * rise * 0.7;
  // dust falling in along a spiral
  for (int i = 0; i < 3; i++) {
    float f = float(i), lr = log(r + 0.04), turn = a / TAU * (26.0 + 9.0 * f) + lr * (3.0 - f) + t * (0.12 + 0.05 * f);
    vec2 g = vec2(turn, lr * (7.0 + 2.0 * f) + t * (0.55 + 0.2 * f)); vec2 id = floor(g), q = fract(g) - 0.5;
    id.x = mod(id.x, 26.0 + 9.0 * f);
    float h = hash(id + f * 31.0);
    vec2 o = vec2(hash(id + 3.1), hash(id + 9.7)) * 0.5 - 0.25;
    float d = length((q - o) * vec2(1.0, 1.3));
    c += mix(amber, vec3(0.55, 0.75, 1.0), fract(h * 7.0)) * smoothstep(0.15, 0.0, d) * step(0.55, h) * wake * smoothstep(0.05, 0.35, r) * (0.55 + 0.9 * full);
  }
  // the spark, then the horizon line that opens from it
  float spark = smoothstep(0.0, 0.05, pr) * (1.0 - rise);
  c += amber * spark * ((0.012 + 0.022 * k) / (length(p - vec2(0.0, -0.62)) + 0.008) + exp(-abs(p.y + 0.62) * 90.0) * exp(-abs(p.x) * 3.0) * 0.8);
  float w = smoothstep(0.08, 0.34, pr) * 1.5, hy = p.y + 0.62;
  float line = 0.0045 / (abs(hy) + 0.004) * smoothstep(w, w * 0.4, abs(p.x)) * step(0.001, w);
  c += (mix(copper, amber, 0.5 + 0.5 * sin(p.x * 3.0 - t * 2.0))) * line * (0.6 + 0.6 * k);
  // floor: copper bars running towards the viewer under the horizon
  if (hy < 0.0) {
    float z = 0.22 / (-hy + 0.015), band = 0.5 + 0.5 * sin(z * 5.0 + t * 4.2);
    c += mix(vec3(0.5, 0.08, 0.25), copper, band) * pow(band, 3.0) * rise * smoothstep(0.0, 0.3, -hy) * 0.75;
    c += vec3(0.25, 0.4, 0.9) * rise * smoothstep(0.03, 0.0, abs(fract(p.x * z * 1.4) - 0.5) - 0.46) * smoothstep(0.02, 0.35, -hy) * 0.6;
  }
  // a ring leaves the centre on every beat
  float ring = (1.0 - mando1) * 1.9;
  c += mix(amber, vec3(0.3, 0.6, 1.0), 1.0 - mando1) * exp(-abs(r - ring) * 38.0) * k * rise * 0.75;
  c += amber * exp(-r * 4.5) * full * 0.35;
  c = title(c, iChannel0, fragCoord / iResolution.xy, PROGRESS * 15.36 - 8.64, 6.72, 2.6, 0.9, 1.07, 0.25, 0.35, vec2(0.5));
  fragColor = vec4(c, 1.0);
}
