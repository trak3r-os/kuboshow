// Octaves of noise, one after another; then the noise bends its own coordinates.
// Mando: 4 = Progress
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p, float octaves) { float n = 0.0, a = 0.5; for (int i = 0; i < 5; i++) { n += a * noise(p) * clamp(octaves - float(i), 0.0, 1.0); p = p * 2.03 + 17.0; a *= 0.5; } return n; }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y * 3.2; float k = mando4, o = 1.0 + k * 8.0, w = smoothstep(0.55, 0.85, k), t = iTime * 0.25;
  float q = w > 0.0 ? fbm(p * 1.1 + t, 4.0) : 0.0, n = fbm(p + 2.6 * w * vec2(q, q * 1.3 - 0.4) + vec2(0.0, -t), o);
  vec3 fire = mix(vec3(0.03, 0.0, 0.08), vec3(0.85, 0.15, 0.1), smoothstep(0.2, 0.55, n)); fire = mix(fire, vec3(1.0, 0.85, 0.35), smoothstep(0.5, 0.8, n));
  fragColor = vec4(mix(vec3(n), fire + 0.25 * q * vec3(0.2, 0.4, 1.0), w), 1.0);
}
