// A floor of isometric cubes; waves of light run across it from the centre on every beat.
// Mando: 1 = Beat
// Mando: 2 = Turn
// Mando: 3 = Glow
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 15.36), 0.0, 1.0)
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
// A title picture that lands from close up and creeps on: secs since it appeared, len it stays.
vec3 title(vec3 c, sampler2D tex, vec2 uv, float secs, float len, float big, float land, float drift, float fin, float fout, vec2 at) {
  if (secs <= 0.0 || secs >= len) return c;
  float s = secs < land ? mix(big, 0.97, smoothstep(0.0, land, secs)) : mix(0.97, drift, smoothstep(land, len, secs));
  vec2 v = (uv - at) / s + 0.5;
  if (v.x < 0.0 || v.y < 0.0 || v.x > 1.0 || v.y > 1.0) return c;
  vec4 w = textureLod(tex, v, 0.0);
  return mix(c, w.rgb, w.a * clamp(secs / fin, 0.0, 1.0) * clamp((len - secs) / fout, 0.0, 1.0));
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1;
  float ang = 0.09 * sin(t * 0.31) + (mando2 - 0.5) * 0.5, zoom = 3.0 - 0.22 * k;
  vec2 q = mat2(cos(ang), sin(ang), -sin(ang), cos(ang)) * p * zoom + vec2(t * 0.22, t * 0.35);
  vec2 s = vec2(1.0, 1.7320508);
  vec2 a = mod(q, s) - s * 0.5, b = mod(q - s * 0.5, s) - s * 0.5;
  vec2 g = dot(a, a) < dot(b, b) ? a : b, id = q - g;
  float an = atan(g.y, g.x);
  float face = an > TAU / 12.0 && an < TAU * 5.0 / 12.0 ? 0.0 : (abs(an) > TAU / 4.0 ? 1.0 : 2.0);   // top, left, right
  vec2 centre = id - vec2(t * 0.22, t * 0.35);
  float dist = length(centre) / zoom, h = hash(floor(id * 3.0 + 0.5));
  float wave = exp(-pow((dist - (1.0 - mando1) * 2.1) * 3.6, 2.0)) * (0.35 + 0.65 * mando1);
  float breathe = smoothstep(0.55, 1.0, sin(dist * 5.0 - t * 2.4 + h * 1.5));
  float lit = clamp(wave + 0.55 * breathe + 0.6 * step(0.93, h), 0.0, 1.0);
  vec3 base = pal(0.08 + dist * 0.22 + h * 0.07);
  float shade = face == 0.0 ? 1.0 : (face == 1.0 ? 0.55 : 0.28);
  vec3 c = mix(base * 0.2 + vec3(0.02, 0.01, 0.07), base * 1.05, lit * mando3) * shade;
  float hex = max(abs(g.x), abs(g.x * 0.5 + g.y * 0.8660254)); hex = max(hex, abs(g.x * 0.5 - g.y * 0.8660254));
  float spoke;
  if (face == 0.0) spoke = min(abs(dot(g, vec2(-0.5, 0.866))), abs(dot(g, vec2(0.5, 0.866))));
  else if (face == 1.0) spoke = min(abs(g.x), abs(dot(g, vec2(-0.5, 0.866))));
  else spoke = min(abs(g.x), abs(dot(g, vec2(0.5, 0.866))));
  float edge = min(0.5 - hex, spoke);
  float px = zoom * 2.0 / iResolution.y;
  c += base * smoothstep(0.03 + px, 0.012, edge) * (0.18 + 0.82 * lit);
  c += base * lit * lit * smoothstep(0.3, 0.02, hex) * (face == 0.0 ? 0.35 : 0.0);
  c *= 1.12 - 0.3 * dot(p, p) * 0.5;
  float secs = PROGRESS * 15.36;
  c = title(c, iChannel0, fragCoord / iResolution.xy, secs, 7.68, 2.6, 0.34, 1.04, 0.16, 0.3, vec2(0.5));
  c = title(c, iChannel0, fragCoord / iResolution.xy, secs - 11.52, 3.84, 2.0, 0.34, 1.05, 0.16, 0.3, vec2(0.5));
  fragColor = vec4(c, 1.0);
}
