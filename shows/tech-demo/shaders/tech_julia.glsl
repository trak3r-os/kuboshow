// z = z * z + c with a growing number of rounds.
// Mando: 4 = Progress
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 z = (fragCoord - 0.5 * iResolution.xy) / iResolution.y * 2.3; float a = iTime * 0.17; vec2 c = 0.7885 * vec2(cos(a + 2.2), sin(a + 2.2));
  float n = 2.0 + floor(46.0 * mando4), k = 0.0, m = 0.0;
  for (int i = 0; i < 48; i++) { if (float(i) >= n) break; z = vec2(z.x * z.x - z.y * z.y, 2.0 * z.x * z.y) + c; m = dot(z, z); if (m > 16.0) break; k += 1.0; }
  float s = k + 1.0 - log2(max(log2(max(m, 1.0001)) * 0.5, 0.0001));
  vec3 col = m > 16.0 ? 0.5 + 0.5 * cos(6.283 * (s * 0.035 + vec3(0.55, 0.7, 0.9))) : vec3(0.02, 0.01, 0.06) + 0.25 * m * vec3(0.3, 0.1, 0.6);
  fragColor = vec4(col, 1.0);
}
