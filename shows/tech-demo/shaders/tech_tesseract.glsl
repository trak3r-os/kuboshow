// 16 corners turned in the XW and YZ planes, divided by their distance along W, joined by 32 edges.
// Mando: 4 = Progress
vec2 project(vec4 p, vec4 r) {
  float x = p.x * r.x - p.w * r.y, w = p.x * r.y + p.w * r.x, y = p.y * r.z - p.z * r.w, z = p.y * r.w + p.z * r.z;
  return vec2(x + z * 0.32, y + z * 0.2) * (1.15 / (3.0 - w));
}
#define P(x, y, z, w) project(vec4(x, y, z, w), r)
#define E(a, b) { vec2 s = b - a, q = p - a; q -= s * clamp(dot(q, s) / dot(s, s), 0.0, 1.0); near = min(near, dot(q, q)); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y * 2.0; float a = iTime * 0.7, b = iTime * 0.45 + 0.5, near = 9.0;
  vec4 r = vec4(cos(a), sin(a), cos(b), sin(b));
  vec2 v0 = P(-1.0, -1.0, -1.0, -1.0), v1 = P(1.0, -1.0, -1.0, -1.0), v2 = P(-1.0, 1.0, -1.0, -1.0), v3 = P(1.0, 1.0, -1.0, -1.0), v4 = P(-1.0, -1.0, 1.0, -1.0), v5 = P(1.0, -1.0, 1.0, -1.0), v6 = P(-1.0, 1.0, 1.0, -1.0), v7 = P(1.0, 1.0, 1.0, -1.0), v8 = P(-1.0, -1.0, -1.0, 1.0), v9 = P(1.0, -1.0, -1.0, 1.0), v10 = P(-1.0, 1.0, -1.0, 1.0), v11 = P(1.0, 1.0, -1.0, 1.0), v12 = P(-1.0, -1.0, 1.0, 1.0), v13 = P(1.0, -1.0, 1.0, 1.0), v14 = P(-1.0, 1.0, 1.0, 1.0), v15 = P(1.0, 1.0, 1.0, 1.0);
  E(v0, v1) E(v2, v3) E(v4, v5) E(v6, v7) E(v8, v9) E(v10, v11) E(v12, v13) E(v14, v15) E(v0, v2) E(v1, v3) E(v4, v6) E(v5, v7) E(v8, v10) E(v9, v11) E(v12, v14) E(v13, v15) E(v0, v4) E(v1, v5) E(v2, v6) E(v3, v7) E(v8, v12) E(v9, v13) E(v10, v14) E(v11, v15) E(v0, v8) E(v1, v9) E(v2, v10) E(v3, v11) E(v4, v12) E(v5, v13) E(v6, v14) E(v7, v15)
  float d = sqrt(near); vec3 hue3 = 0.55 + 0.45 * cos(6.283 * (length(p) * 0.35 - iTime * 0.08 + vec3(0.85, 0.3, 0.6)));
  vec3 c = vec3(0.015, 0.015, 0.045) + hue3 * (0.010 / (d + 0.012)) + vec3(1.0) * smoothstep(0.014, 0.006, d);
  fragColor = vec4(c, 1.0);
}
