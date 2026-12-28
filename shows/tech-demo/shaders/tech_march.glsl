// Sphere tracing with a growing step budget; the two shapes melt with a smooth minimum.
// Mando: 4 = Progress
float smin(float a, float b, float k) { float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0); return mix(b, a, h) - k * h * (1.0 - h); }
float map(vec3 p) {
  float t = iTime, a = t * 0.6; vec3 q = p; q.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * q.xz; q.xy = mat2(cos(a), sin(a), -sin(a), cos(a)) * q.xy;
  float torus = length(vec2(length(q.xz) - 1.05, q.y)) - 0.32;
  float ball = length(p - vec3(1.25 * sin(t), 0.7 * cos(t * 1.3), 0.5 * sin(t * 0.7))) - 0.5;
  return smin(torus, ball, 0.45);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y; vec3 ro = vec3(0.0, 0.5, -4.2), rd = normalize(vec3(uv.x, uv.y - 0.05, 1.25));
  float n = 2.0 + floor(28.0 * mando4 * mando4), used = 0.0, far = rd.y < -0.01 ? -(ro.y + 1.45) / rd.y : 99.0, t = far, d;
  float along = dot(ro, rd), gap = along * along - dot(ro, ro) + 4.0;      // only rays that meet a ball of radius 2 march at all
  if (gap > 0.0) {
    float s = -along - sqrt(gap), end = -along + sqrt(gap);
    for (int i = 0; i < 30; i++) { if (float(i) >= n) break; d = map(ro + rd * s); s += d; used += 1.0; if (d < 0.012 || s > end) break; }
    if (s < end) t = min(s, far);
  }
  vec3 sky = mix(vec3(0.05, 0.02, 0.12), vec3(0.35, 0.12, 0.35), smoothstep(0.5, -0.3, uv.y)), c = sky;
  if (t < 14.0) {
    bool ground = t == far; vec3 p = ro + rd * t; vec2 e = vec2(0.015, -0.015);
    vec3 nor = ground ? vec3(0.0, 1.0, 0.0) : normalize(e.xyy * map(p + e.xyy) + e.yyx * map(p + e.yyx) + e.yxy * map(p + e.yxy) + e.xxx * map(p + e.xxx));
    vec3 l = normalize(vec3(0.6, 0.9, -0.6)); float dif = max(dot(nor, l), 0.0), ao = ground ? clamp(0.25 + 0.28 * length(p.xz), 0.0, 1.0) : 1.0;
    vec3 base = ground ? vec3(0.25 + 0.35 * mod(floor(p.x) + floor(p.z), 2.0)) * vec3(0.7, 0.75, 1.0) : 0.5 + 0.5 * cos(6.283 * (0.12 * p.x + iTime * 0.05 + vec3(0.0, 0.33, 0.67)));
    c = base * (0.18 + 0.95 * dif) * (0.35 + 0.65 * ao) + pow(max(dot(reflect(rd, nor), l), 0.0), 24.0) * (ground ? 0.0 : 1.0) + 0.25 * pow(1.0 + dot(rd, nor), 3.0) * (ground ? 0.0 : 1.0);
    c = mix(c, sky, smoothstep(5.0, 14.0, t));
  }
  c = mix(c, vec3(0.1, 0.9, 1.0) * used / 30.0, 0.35 * (1.0 - smoothstep(0.6, 0.85, mando4)));   // the cost of each pixel, until the picture is complete
  fragColor = vec4(c, 1.0);
}
