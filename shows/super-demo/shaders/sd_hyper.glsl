// Hyperspace: four rings of star streaks around a breathing nebula.
// Mando: 1 = Beat
// Mando: 3 = Nebula
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 7.68), 0.0, 1.0)
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + 1.0), f.x), f.y); }
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
vec3 neon(float x) { float s = fract(x) * 3.0; vec3 a = vec3(0.04, 0.85, 1.0), b = vec3(0.42, 0.16, 1.0), m = vec3(1.0, 0.12, 0.6); return s < 1.0 ? mix(a, b, s) : s < 2.0 ? mix(b, m, s - 1.0) : mix(m, a, s - 2.0); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1;
  p += 0.09 * vec2(sin(t * 0.7), cos(t * 0.53));
  float r = length(p), a = atan(p.y, p.x) / TAU;
  float swirl = a + 0.05 * sin(r * 3.0 - t);
  vec2 n = vec2(cos(swirl * TAU), sin(swirl * TAU)) * 2.2 + vec2(r * 2.0 - t * 1.3, 0.0);
  float neb = noise(n) * 0.65 + noise(n * 2.7 + 4.0) * 0.35; neb = neb * neb * neb;
  vec3 c = vec3(0.008, 0.006, 0.03) + neon(0.25 + neb * 0.55) * neb * smoothstep(0.02, 0.6, r) * mando3 * 1.5;
  float len = 0.06 + 0.42 * PROGRESS;
  for (int i = 0; i < 4; i++) {
    float f = float(i), cells = 42.0 + 23.0 * f;
    float u = a * cells + f * 0.37, id = mod(floor(u), cells), h = hash(vec2(id, f));
    float z = fract(hash(vec2(f, id)) + t * (0.22 + 0.22 * h));
    float head = z * z * 2.1, tail = head * (1.0 - len * (0.5 + h));
    float side = abs(fract(u) - 0.5) / cells * TAU * r;
    float along = smoothstep(tail - 0.01, head, r) * step(r, head + 0.008);
    float wdt = 0.003 + 0.011 * z;
    c += mix(vec3(1.0), pal(h * 0.5 + f * 0.11), 0.65) * smoothstep(wdt, wdt * 0.2, side) * along * z * 1.7;
  }
  c += neon(0.05) * (0.05 + 0.06 * k) / (r + 0.07) * (0.35 + 0.65 * PROGRESS) * smoothstep(1.4, 0.0, r);
  fragColor = vec4(c, 1.0);
}
