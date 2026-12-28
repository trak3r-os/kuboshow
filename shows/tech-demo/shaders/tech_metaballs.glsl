// Six balls join one by one. Outside the skin, thin lines show the field they add up.
// Mando: 4 = Progress
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y; float t = iTime * 0.8, n = 1.0 + mando4 * 7.0, field = 0.0; vec3 tint = vec3(0.0);
  for (int i = 0; i < 6; i++) {
    float k = float(i); vec2 c = vec2(0.46 * sin(t * (0.5 + 0.13 * k) + k * 1.9), 0.2 * cos(t * (0.7 + 0.11 * k) + k * 2.6)), d = p - c;
    float f = 0.0095 * clamp(n - k, 0.0, 1.0) / (dot(d, d) + 0.0004); field += f; tint += f * (0.5 + 0.5 * cos(6.283 * (k * 0.17 + vec3(0.0, 0.33, 0.67))));
  }
  tint /= max(field, 0.001); float inside = smoothstep(0.97, 1.03, field), lines = smoothstep(0.12, 0.0, abs(fract(field * 6.0) - 0.5) - 0.36) * smoothstep(0.08, 0.4, field);
  vec3 c = vec3(0.015, 0.015, 0.05) + tint * (0.10 + 0.22 * lines) * smoothstep(0.02, 0.6, field) * (1.0 - inside);
  c = mix(c, tint * (0.45 + 0.4 * clamp(field - 1.0, 0.0, 1.0)) + 0.5 * smoothstep(3.0, 9.0, field), inside) + vec3(0.8, 0.95, 1.0) * exp(-abs(field - 1.0) * 16.0);
  fragColor = vec4(c, 1.0);
}
