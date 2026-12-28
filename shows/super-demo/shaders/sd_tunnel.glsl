// A hexagonal corridor of light panels; the panels answer the beat.
// Mando: 1 = Beat
// Mando: 2 = Twist
// Mando: 3 = Glow
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec3 neon(float x) { float s = fract(x) * 3.0; vec3 a = vec3(0.04, 0.85, 1.0), b = vec3(0.42, 0.16, 1.0), m = vec3(1.0, 0.12, 0.6); return s < 1.0 ? mix(a, b, s) : s < 2.0 ? mix(b, m, s - 1.0) : mix(m, a, s - 2.0); }
vec3 pal(float x) { return neon(x + hue - 0.5); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1;
  p -= 0.16 * vec2(sin(t * 0.61), cos(t * 0.47));
  float r0 = length(p), a = atan(p.y, p.x) / TAU + 0.035 * sin(t * 0.4) + (mando2 - 0.5) * 0.35 * r0;
  float seg = (fract(a * 6.0) - 0.5) / 6.0 * TAU;
  float r = r0 * cos(seg);                                   // distance to a hexagon, not to a circle
  float z = 0.55 / (r + 0.015) + t * 1.4;          // under 3 panels a second past any point
  vec2 g = vec2(a * 18.0, z * 2.0), id = floor(g), q = fract(g) - 0.5; id.x = mod(id.x, 18.0);
  float h = hash(id);
  vec2 edge = 0.5 - abs(q);
  float soft = 0.012 + 0.03 / (r * 18.0 + 1.0);
  float grid = smoothstep(0.05 + soft, 0.05 - soft, min(edge.x, edge.y));
  float panel = smoothstep(0.08, 0.12, min(edge.x, edge.y));
  float wave = smoothstep(0.55, 1.0, sin(floor(z * 2.0) * 0.55 - t * 3.0));
  float on = step(0.80, h) * (0.35 + 0.65 * k) + wave * 0.55;
  vec3 c = vec3(0.015, 0.01, 0.045) + pal(floor(z * 2.0) * 0.035) * panel * on;
  c += pal(0.5 + z * 0.02) * grid * (0.55 + 0.45 * k) * mando3 * 1.5;
  c += pal(0.15) * smoothstep(0.035, 0.0, (0.5 - abs(fract(a * 6.0) - 0.5)) / 6.0 * TAU * r0) * 0.9;
  c *= smoothstep(0.02, 0.45, r);
  c += pal(0.62) * exp(-r0 * 5.5) * (0.55 + 0.35 * k);
  fragColor = vec4(c, 1.0);
}
