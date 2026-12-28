// Finale fireworks: five shells at a time over a turning fan of light.
// Mando: 1 = Beat
// Mando: 4 = Progress
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1;
  vec2 o = p - vec2(0.0, -1.35); float a = atan(o.y, o.x), r = length(o);
  float fan = smoothstep(0.1, 0.9, sin(a * 22.0 + t * 0.8)) * smoothstep(0.1, 0.9, sin(a * 9.0 - t * 0.5) * 0.5 + 0.5);
  vec3 c = mix(vec3(0.06, 0.01, 0.12), vec3(0.005, 0.008, 0.04), smoothstep(-1.0, 0.9, p.y));
  c += pal(a * 0.32 + t * 0.03) * fan * exp(-r * 1.0) * (0.55 + 0.25 * k);
  vec2 g = p * 24.0; float s = hash(floor(g));
  c += vec3(0.8, 0.85, 1.0) * step(0.94, s) * smoothstep(0.15, 0.02, length(fract(g) - 0.5)) * 0.6;
  for (int i = 0; i < 5; i++) {
    float f = float(i), cyc = t * 0.52 + f * 0.2, age = fract(cyc), n = floor(cyc) + f * 37.0;
    vec2 centre = vec2(hash(vec2(n, 1.0)) * 2.1 - 1.05, hash(vec2(n, 2.0)) * 1.0 - 0.15);
    vec2 q = p - centre; float go = 1.0 - exp(-age * 4.2);
    q.y += 0.22 * age * age;
    float rq = length(q);
    if (rq > 1.15) continue;
    float count = 30.0, u = atan(q.y, q.x) / TAU * count, id = mod(floor(u), count);
    float h = hash(vec2(id, n)), reach = go * (0.42 + 0.38 * hash(vec2(n, 3.0))) * (0.72 + 0.36 * h);
    float side = abs(fract(u) - 0.5) / count * TAU * rq;
    float life = 1.0 - smoothstep(0.45, 1.0, age);
    float head = length(vec2(side, rq - reach));
    float trail = smoothstep(0.012, 0.0, side) * smoothstep(reach - 0.16 * (1.0 - age), reach, rq) * step(rq, reach);
    vec3 col = pal(hash(vec2(n, 4.0)) + 0.1 * step(0.6, h));
    c += col * (smoothstep(0.034, 0.005, head) * 1.4 + 0.008 / (head + 0.02) + trail * 0.75) * life * (0.75 + 0.25 * sin(t * 9.0 + h * 40.0) * step(0.55, age));
    c += col * exp(-rq * 9.0) * exp(-age * 9.0) * 0.55;
  }
  fragColor = vec4(c, 1.0);
}
