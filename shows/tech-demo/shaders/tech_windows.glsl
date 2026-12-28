// A house front as one distance field; light, fire and neon all start at the window edges.
// Mando: 4 = Progress
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + 1.0), f.x), f.y); }
float box(vec2 p, vec2 b) { vec2 d = abs(p) - b; return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0); }
float windows(vec2 p) {
  vec2 q = p; q.x = mod(q.x + 0.21, 0.42) - 0.21; if (abs(p.x) > 0.63) q.x = abs(p.x) - 0.42;
  float top = box(q - vec2(0.0, 0.27), vec2(0.075, 0.1));
  vec2 s = vec2(abs(p.x) - 0.42, p.y + 0.12); float low = max(length(s - vec2(0.0, clamp(s.y, -0.2, 0.03))) - 0.09, -s.y - 0.12);
  vec2 g = p + vec2(0.0, 0.16); float door = max(length(g - vec2(0.0, clamp(g.y, -0.4, 0.09))) - 0.11, -g.y - 0.3);
  return min(top, min(low, door));
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y; p.y -= 0.02;
  float d = windows(p), px = 1.5 / iResolution.y, out_ = max(d, 0.0), t = iTime;
  vec2 b = vec2(p.x + 0.045 * mod(floor(p.y / 0.045), 2.0), p.y) / vec2(0.09, 0.045), j = abs(fract(b) - 0.5);
  vec3 wall = vec3(0.17, 0.12, 0.16) * (0.75 + 0.4 * hash(floor(b))) * (1.0 - 0.6 * smoothstep(0.42, 0.49, max(j.x, j.y)));
  vec3 rings = (0.5 + 0.5 * cos(6.283 * (d * 1.6 - t * 0.2 + vec3(0.0, 0.33, 0.67)))) * smoothstep(0.1, 0.9, 0.5 + 0.5 * cos(95.0 * d - t * 5.0)) * exp(-3.5 * out_);
  float n = noise(vec2(p.x * 9.0, p.y * 7.0 - t * 2.6)) * 0.65 + noise(vec2(p.x * 21.0, p.y * 15.0 - t * 4.6)) * 0.35, below = max(windows(p - vec2(0.0, 0.07 + 0.09 * n)), 0.0);
  float heat = clamp(1.25 * n + 0.35 - 11.0 * min(below, out_ * 1.3), 0.0, 1.0); vec3 fire = vec3(1.7, 0.75, 0.2) * vec3(heat, heat * heat, heat * heat * heat) * 1.3;
  vec3 neon = (0.5 + 0.5 * cos(6.283 * (atan(p.y, p.x) / 6.283 + t * 0.3 + vec3(0.0, 0.33, 0.67)))) * (0.012 / (abs(d - 0.018) + 0.006) + 0.0035 / (abs(d - 0.05 - 0.012 * sin(t * 3.0)) + 0.004));
  float a = smoothstep(0.32, 0.38, mando4), c2 = smoothstep(0.65, 0.71, mando4); vec3 fx = mix(mix(rings, fire, a), neon, c2);
  vec3 c = wall * (0.55 + fx) + fx * 0.85;
  if (d < 0.0) c = vec3(0.015, 0.02, 0.05);                                    // the glass stays dark: light never spills into the room
  c = mix(c, vec3(1.0), smoothstep(px * 1.8, px * 0.5, abs(d)) * 0.8);
  fragColor = vec4(c, 1.0);
}
