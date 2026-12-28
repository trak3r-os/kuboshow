// The riser: squares rush out of the centre, turning, faster and faster.
// Mando: 1 = Beat
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 7.68), 0.0, 1.0)
#define TAU 6.28318
vec3 neon(float x) { float s = fract(x) * 3.0; vec3 a = vec3(0.04, 0.85, 1.0), b = vec3(0.42, 0.16, 1.0), m = vec3(1.0, 0.12, 0.6); return s < 1.0 ? mix(a, b, s) : s < 2.0 ? mix(b, m, s - 1.0) : mix(m, a, s - 2.0); }
vec3 pal(float x) { return neon(x + hue - 0.75); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float k = mando1 * mando1, pr = PROGRESS;
  float ph = iTime * 0.5 + pr * pr * 9.0;          // at most 2.8 bands a second past any point: safe for flicker
  float r = length(p), lr = log(r + 0.001);
  float tw = 0.55 * sin(lr * 1.3 - ph * 0.45);
  vec2 q = mat2(cos(tw), sin(tw), -sin(tw), cos(tw)) * p;
  float sq = max(abs(q.x), abs(q.y));
  float v = log(sq + 0.001) * 3.4 - ph, id = floor(v), f = fract(v);
  vec3 col = pal(id * 0.085);
  float band = smoothstep(0.0, 0.08, f) * smoothstep(0.62, 0.45, f);
  vec3 c = vec3(0.01, 0.006, 0.035) + col * band * (0.2 + 0.55 * pr) + col * exp(-abs(f - 0.06) * 30.0) * (0.55 + 0.45 * k);
  float spoke = abs(fract(atan(q.y, q.x) / TAU * 16.0 + id * 0.5) - 0.5);
  c *= 0.55 + 0.45 * smoothstep(0.08, 0.14, spoke);
  c += pal(0.5) * pow(0.5 + 0.5 * sin(atan(p.y, p.x) * 24.0 + iTime * 2.0), 8.0) * smoothstep(0.35, 1.5, r) * pr * 0.55;
  c *= smoothstep(0.0, 0.16, sq);
  c += pal(0.15) * exp(-r * 7.0) * (0.35 + 1.1 * pr) * (0.8 + 0.3 * k);
  fragColor = vec4(c, 1.0);
}
