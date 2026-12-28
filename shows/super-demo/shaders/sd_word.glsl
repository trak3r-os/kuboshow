// Two words that slam in one after the other, over fans of laser light; everything else stays see-through.
// Mando: 1 = Beat
//! iChannel0 = textura:circuitos
//! iChannel1 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 7.68), 0.0, 1.0)
#define TAU 6.28318
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy, p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1;
  vec2 o = p - vec2(0.0, -1.15); float a = atan(o.x, o.y), r = length(o);
  float one = pow(0.5 + 0.5 * cos(a * 17.0 + sin(t * 1.3) * 3.0), 24.0), two = pow(0.5 + 0.5 * cos(a * 11.0 - sin(t * 0.9) * 4.0), 30.0);
  float fade = smoothstep(2.4, 0.2, r) * (0.65 + 0.35 * k);
  vec3 c = vec3(0.45, 0.85, 1.0) * one + vec3(1.0, 0.45, 0.85) * two;
  float alpha = clamp((one + two) * fade, 0.0, 0.85);
  c /= max(one + two, 0.001);
  float secs = PROGRESS * 7.68, len = 3.84;
  bool second = secs >= len; if (second) secs -= len;
  float z = secs < 0.34 ? mix(2.3, 0.96, smoothstep(0.0, 0.34, secs)) : mix(0.96, 1.07, smoothstep(0.34, len, secs));
  vec2 v = (uv - 0.5) / z + 0.5;
  if (v.x > 0.0 && v.y > 0.0 && v.x < 1.0 && v.y < 1.0) {
    vec4 w = second ? textureLod(iChannel1, v, 0.0) : textureLod(iChannel0, v, 0.0);
    float wa = w.a * clamp(secs / 0.16, 0.0, 1.0) * clamp((len - secs) / 0.3, 0.0, 1.0);
    float all_ = wa + alpha * (1.0 - wa);
    c = (w.rgb * wa + c * alpha * (1.0 - wa)) / max(all_, 0.001);
    alpha = all_;
  }
  fragColor = vec4(c, alpha);
}
