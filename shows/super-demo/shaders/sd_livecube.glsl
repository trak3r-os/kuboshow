// The live Amiga picture wrapped on a turning cube, with its reflection on a dark floor.
// ch0 = video:captura0 (or a still). Mando: 1 = Beat
//! iChannel0 = textura:circuitos
//! iChannel1 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 7.68), 0.0, 1.0)
#define TAU 6.28318
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
vec3 screen(vec2 uv, float tintOff) {
  vec3 s = textureLod(iChannel0, mix(vec2(0.213, 0.043), vec2(0.853, 0.931), uv), 0.0).rgb;
  float l = dot(s, vec3(0.3, 0.6, 0.1));
  vec3 tint = pal(tintOff + l * 0.55 + (uv.x + uv.y) * 0.22);
  float grey = 1.0 - smoothstep(0.05, 0.3, max(abs(s.r - s.g), abs(s.g - s.b)));   // a plain Workbench gets colour, an effect keeps its own
  return mix(s, l * tint * 1.45, grey * 0.8);
}
mat3 turn(float a, float b) { float ca = cos(a), sa = sin(a), cb = cos(b), sb = sin(b); return mat3(ca, 0, -sa, 0, 1, 0, sa, 0, ca) * mat3(1, 0, 0, 0, cb, sb, 0, -sb, cb); }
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
  float r = length(p - vec2(0.0, 0.06)), a = atan(p.y - 0.06, p.x);
  float ray = pow(0.5 + 0.5 * sin(a * 16.0 + t * 0.9), 6.0);
  vec3 c = vec3(0.008, 0.015, 0.05) + pal(0.0) * ray * smoothstep(0.3, 1.5, r) * 0.22 + pal(0.12) * exp(-r * 2.2) * (0.2 + 0.18 * k);
  c += pal(0.3) * exp(-abs(fract(r * 1.6 - t * 0.55) - 0.5) * 26.0) * 0.16 * smoothstep(0.5, 1.0, r);
  float floorY = -0.66; bool mirrored = p.y < floorY;
  vec2 sp = p; if (mirrored) { sp.y = 2.0 * floorY - p.y; sp.x += 0.012 * sin(p.y * 90.0 + t * 3.0); }
  mat3 m = turn(t * 0.62 + 0.5, -0.42 + 0.2 * sin(t * 0.43));
  float size = 0.69 + 0.03 * k + 0.08 * smoothstep(0.0, 1.0, PROGRESS);
  vec3 ro = vec3(0.0, 0.0, -5.2), rd = normalize(vec3(sp - vec2(0.0, 0.08), 3.2));
  vec3 o = ro * m, d = rd * m;
  vec3 inv = 1.0 / d, n0 = -inv * o, n1 = abs(inv) * size, t1 = n0 - n1, t2 = n0 + n1;
  float tn = max(max(t1.x, t1.y), t1.z), tf = min(min(t2.x, t2.y), t2.z);
  vec3 floorCol = vec3(0.006, 0.012, 0.035) + pal(0.0) * exp(-abs(p.y - floorY) * 22.0) * 0.5;
  if (mirrored) {
    vec2 g = vec2(p.x / (floorY - p.y + 0.1), 0.5 / (floorY - p.y + 0.1) + t);
    floorCol += pal(0.45) * smoothstep(0.06, 0.0, min(abs(fract(g.x * 1.5) - 0.5), abs(fract(g.y * 1.5) - 0.5))) * smoothstep(0.0, 0.25, floorY - p.y) * 0.4;
    c = floorCol;
  }
  if (tn < tf && tf > 0.0) {
    vec3 h = (o + d * tn) / size;
    vec3 n = step(vec3(tn), t1) * -sign(d);
    vec2 uv = abs(n.x) > 0.5 ? vec2(h.z * n.x, h.y) : abs(n.y) > 0.5 ? vec2(h.x, h.z * n.y) : vec2(-h.x * n.z, h.y);
    vec3 w = m * n; float dif = 0.62 + 0.45 * max(dot(w, normalize(vec3(-0.4, 0.55, -0.75))), 0.0);
    vec3 face = screen(uv * 0.5 + 0.5, dot(n, vec3(0.17, 0.41, 0.63))) * dif;
    float edge = 1.0 - max(abs(uv.x), abs(uv.y));
    face = mix(face, pal(0.5) * (1.1 + 0.5 * k), smoothstep(0.075, 0.035, edge));
    face += vec3(1.0) * smoothstep(0.018, 0.0, edge - 0.01);
    c = mirrored ? mix(floorCol, face, 0.38 * smoothstep(0.55, 0.0, floorY - p.y)) : face;
  }
  c = title(c, iChannel1, fragCoord / iResolution.xy, PROGRESS * 7.68 - 0.48, 7.2, 1.25, 0.8, 1.0, 0.5, 0.3, vec2(0.5));
  fragColor = vec4(c, 1.0);
}
