// Twelve samples from every pixel towards a moving lamp; a turning lattice blocks some of them.
// Mando: 4 = Progress
float open(vec2 q, mat2 m) { q = m * q; vec2 g = abs(fract(q * 3.2) - 0.5); return smoothstep(0.30, 0.34, max(g.x, g.y)); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y; float a = iTime * 0.12, sum = 0.0, decay = 1.0;
  mat2 m = mat2(cos(a), sin(a), -sin(a), cos(a)); vec2 lamp = vec2(0.42 * sin(iTime * 0.5), 0.2 * cos(iTime * 0.7)), q = p, stride = (lamp - p) * 0.92 / 12.0;
  float n = 1.0 + floor(mando4 * 14.0);
  for (int i = 0; i < 12; i++) { if (float(i) >= n) break; sum += open(q, m) * decay; decay *= 0.88; q += stride; }
  float d = length(p - lamp), shaft = pow(sum / 5.2, 2.0);
  vec3 c = mix(vec3(1.0, 0.75, 0.35), vec3(0.35, 0.3, 1.0), smoothstep(0.0, 0.9, d)) * shaft * (0.25 + 0.5 / (d * 2.5 + 0.5));
  c *= 0.25 + 0.75 * open(p, m); c += vec3(1.0, 0.95, 0.8) * 0.004 / (d * d + 0.004);
  fragColor = vec4(c, 1.0);
}
