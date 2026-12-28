// Distance rings around three shapes, and the circles a ray draws while it looks for them.
// Mando: 4 = Progress
float box(vec2 p, vec2 b) { vec2 d = abs(p) - b; return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0); }
float map(vec2 p) {
  float t = iTime * 0.5, a = t * 0.7;
  vec2 q = p - vec2(0.42, 0.06 * sin(t)); q = mat2(cos(a), sin(a), -sin(a), cos(a)) * q;
  float d = min(length(p - vec2(-0.05, 0.16 + 0.05 * cos(t))) - 0.11, box(q, vec2(0.13, 0.09)) - 0.02);
  return min(d, length(p - vec2(0.1, -0.24)) - 0.07);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
  float d = map(p), px = 1.5 / iResolution.y;
  vec3 c = d > 0.0 ? vec3(0.95, 0.55, 0.2) : vec3(0.25, 0.65, 1.0);
  c *= 1.0 - exp(-7.0 * abs(d)); c *= 0.75 + 0.25 * cos(150.0 * d - iTime * 3.0 * sign(d));
  c = mix(c, vec3(1.0), smoothstep(px * 2.0, px, abs(d)));
  vec2 ro = vec2(-0.6, -0.12), rd = normalize(vec2(1.0, 0.24 * sin(iTime * 0.6))); float t = 0.0, n = 1.0 + floor(mando4 * 14.0);
  for (int i = 0; i < 14; i++) {
    if (float(i) >= n) break;
    vec2 o = ro + rd * t; float r = map(o), e = length(p - o);
    c = mix(c, vec3(0.4, 1.0, 0.75), 0.9 * smoothstep(px * 2.2, px, abs(e - r))); c = mix(c, vec3(1.0), smoothstep(0.009, 0.006, e));
    if (r < 0.004 || t > 1.4) break;
    t += r;
  }
  float s = dot(p - ro, rd); if (s > 0.0 && s < t) c = mix(c, vec3(1.0), smoothstep(px * 1.6, px * 0.6, length(p - ro - rd * s)));
  fragColor = vec4(c, 1.0);
}
