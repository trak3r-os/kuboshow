// Mando: 4 = Progress: from 16 huge pixels to the full picture
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  float size = max(1.0, iResolution.y / 6.0 * pow(1.0 - clamp(mando4 * 1.25, 0.0, 1.0), 2.2));
  vec2 cell = floor(fragCoord / size), pix = (cell + 0.5) * size, uv = pix / iResolution.xy;
  vec2 q = (uv - 0.5) * vec2(iResolution.x / iResolution.y, 1.0);
  vec3 c = vec3(uv, 0.5 + 0.5 * sin(iTime));
  float ring = length(q - 0.22 * vec2(cos(iTime), sin(iTime * 1.3))) - 0.13;
  c = mix(c, 1.0 - c, smoothstep(0.01, 0.0, ring));
  vec2 f = fract(fragCoord / size);
  if (size > 5.0) c *= 0.55 + 0.45 * step(0.06, min(f.x, f.y));
  float turn = mod(iTime * 60.0, 200.0), order = cell.x + cell.y * 9.0;
  if (size > 14.0) c += 0.5 * exp(-abs(order - turn));
  fragColor = vec4(c, 1.0);
}
