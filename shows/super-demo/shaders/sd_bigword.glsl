// A huge word from a picture, waving and pumping with the beat; made to be used as a mask or a title.
// ch0 = picture (red = face, green = thick rim, alpha). Mando: 1 = Beat
// Mando: 2 = What to draw (0 face only: the mask, 1 rim and glow only, 0.75 rim over a tunnel drawn here)
// Mando: 3 = Cells: 0 = whole picture, 1 = 2 x 2 cells picked by Progress
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 7.68), 0.0, 1.0)
#define TAU 6.28318
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy; float t = iTime, k = mando1 * mando1;
  vec2 q = uv - 0.5;
  bool cells = mando3 > 0.5;
  if (cells) {
    float n = min(floor(PROGRESS * 4.0), 3.0), local = fract(PROGRESS * 4.0);
    q /= 1.28 - 0.28 * smoothstep(0.0, 0.16, local) + 0.05 * k + 0.12 * local;
    vec2 v = q + 0.5;
    if (any(lessThan(v, vec2(0.0))) || any(greaterThan(v, vec2(1.0)))) { fragColor = vec4(0.0); return; }
    vec2 cell = vec2(mod(n, 2.0), 1.0 - floor(n / 2.0));
    vec4 c = textureLod(iChannel0, (cell + v) * 0.5, 0.0);
    fragColor = vec4(mix(vec3(0.02, 0.0, 0.08), mix(pal(v.y * 0.6 - t * 0.2), vec3(1.0), smoothstep(0.55, 1.0, sin((v.x + v.y) * 9.0 - t * 5.0))), c.r), c.a);
    return;
  }
  q /= 1.0 + 0.028 * k;
  vec2 v = q + 0.5;
  v.y += 0.018 * sin(v.x * 7.0 + t * 3.0);
  v.x += 0.008 * sin(v.y * 11.0 + t * 2.3);
  vec4 c = textureLod(iChannel0, v, 0.0);
  if (mando2 < 0.5) fragColor = vec4(1.0, 1.0, 1.0, c.r * c.a);
  else {
    float face = c.r * c.a, rim = clamp(c.g * c.a - face, 0.0, 1.0);
    vec3 line = mix(vec3(1.0, 0.96, 0.88), pal(v.x * 0.8 + t * 0.25), 0.25 + 0.5 * (0.5 + 0.5 * sin(v.x * 12.0 - t * 4.0)));
    fragColor = vec4(mix(vec3(0.03, 0.0, 0.08), line, rim), clamp(c.a - face, 0.0, 1.0));
    if (mando2 < 0.9) {                                  // the lighter scene: a dim tunnel of squares behind, no second clip
      vec2 p = (uv - 0.5) * vec2(2.667, 2.0);
      float d = max(abs(p.x), abs(p.y)) + 0.02, depth = 0.55 / d + t * 1.2;
      float check = mod(floor(depth * 2.0) + floor(atan(p.y, p.x) * 3.8197), 2.0);
      vec3 back = mix(vec3(0.01, 0.015, 0.07), vec3(0.1, 0.13, 0.34), check) * smoothstep(0.05, 0.9, d) * (1.0 + 0.5 * k);
      fragColor = vec4(mix(back, fragColor.rgb, fragColor.a), 1.0 - face);
    }
  }
}
