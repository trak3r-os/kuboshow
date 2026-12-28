// First the two coordinates as a flat map, then the same picture read through angle and 1 / distance.
// Mando: 4 = Progress
vec3 tile(vec2 uv) {
  vec2 g = fract(uv * vec2(12.0, 6.0)), id = floor(uv * vec2(12.0, 6.0)); float edge = step(0.07, min(g.x, g.y)) * step(max(g.x, g.y), 0.93);
  return (0.5 + 0.5 * cos(6.283 * (mod(id.x + id.y, 12.0) / 12.0 + vec3(0.0, 0.33, 0.67)))) * (0.25 + 0.75 * edge) * (0.55 + 0.45 * mod(id.x + id.y, 2.0));
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y; float k = smoothstep(0.25, 0.6, mando4), r = length(p - 0.12 * k * vec2(sin(iTime * 0.7), cos(iTime * 0.9)));
  vec2 q = p - 0.12 * k * vec2(sin(iTime * 0.7), cos(iTime * 0.9)), flat_uv = p * vec2(0.5, 0.9);
  vec2 pole = vec2(atan(q.y, q.x) / 6.28318, 0.28 / max(r, 0.02));
  vec2 uv = mix(flat_uv, pole, k) + vec2(iTime * 0.03, iTime * 0.35);
  fragColor = vec4(tile(uv) * mix(1.0, smoothstep(0.02, 0.35, r) * 1.25, k), 1.0);
}
