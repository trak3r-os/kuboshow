// Mando: 4 = Progress: one more wave each quarter, then colour
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y * 7.0;
  float t = iTime * 1.2, k = mando4 * 6.0, v = 0.0;
  v += sin(p.x + t) * clamp(k, 0.0, 1.0);
  v += sin(p.y * 1.3 - t * 0.8) * clamp(k - 1.0, 0.0, 1.0);
  v += sin((p.x + p.y) * 0.7 + t) * clamp(k - 2.0, 0.0, 1.0);
  v += sin(length(p) * 1.8 - t * 1.6) * clamp(k - 3.0, 0.0, 1.0);
  vec3 grey = vec3(0.5 + 0.13 * v), c = 0.5 + 0.5 * cos(6.283 * (v * 0.22 + t * 0.05 + vec3(0.0, 0.33, 0.67)));
  fragColor = vec4(mix(grey, c, smoothstep(3.9, 4.6, k)), 1.0);
}
