// The demo scroller: big letters riding a sine, coloured by copper bars, over a transparent background.
// ch0 = the strip picture (8 rows of 1920 x 128, red = face, alpha = face and outline).
// Mando: 1 = Beat
// Mando: 2 = First row (0 to 1 = row 0 to 8)
// Mando: 3 = Height
//! iChannel0 = textura:circuitos
//! iChannel1 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 15.36), 0.0, 1.0)
#define TAU 6.28318
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
vec4 ink(float x, float y, float first) {
  if (y < 0.0 || y > 1.0 || x < 0.0) return vec4(0.0);
  float row = first + mod(floor(x / 1920.0), 4.0);
  return textureLod(iChannel0, vec2(fract(x / 1920.0), 1.0 - (row + 1.0 - y) / 8.0), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy; float t = iTime;
  vec2 s = vec2(uv.x * 800.0, uv.y * 600.0);                     // design pixels
  float first = floor(mando2 * 8.0 + 0.5), size = 128.0;
  float x = s.x - 460.0 + PROGRESS * 4500.0;
  float base = 24.0 + mando3 * 420.0;
  float wave = 34.0 * sin(s.x * 0.0105 + t * 3.1);
  float y = (s.y - base - wave) / size;
  vec4 col = vec4(0.0);
  if (y > -0.15 && y < 1.15) {
    vec4 sh = ink(x - 9.0, y + 0.085, first), a = ink(x, y, first);
    col = vec4(0.02, 0.0, 0.06, sh.a * 0.75);
    float band = fract(y * 2.2 - t * 0.6 + s.x * 0.0012);
    vec3 face = pal(y * 0.55 + s.x * 0.0007 - t * 0.12) * (0.85 + 0.55 * smoothstep(0.5, 0.0, abs(band - 0.5)));
    face = mix(face, vec3(1.0, 0.98, 0.92), smoothstep(0.035, 0.0, abs(y - 0.56)));
    vec3 line = vec3(0.04, 0.0, 0.1);
    vec3 both = mix(line, face, a.r);
    col.rgb = mix(col.rgb, both, a.a); col.a = max(col.a, a.a);
  }
  if (mando2 > 0.25) {                                         // the finale: logo above, then down to black
    float secs = PROGRESS * 15.36 - 0.96;
    float z = secs < 1.2 ? mix(0.2, 0.56, smoothstep(0.0, 1.2, secs)) : mix(0.56, 0.6, (secs - 1.2) / 10.8);
    vec2 v = (uv - vec2(0.5, 0.71)) / z + 0.5;
    if (secs > 0.0 && secs < 12.0 && v.x > 0.0 && v.y > 0.0 && v.x < 1.0 && v.y < 1.0) {
      vec4 w = textureLod(iChannel1, v, 0.0);
      float a = w.a * clamp(secs / 0.6, 0.0, 1.0) * clamp((12.0 - secs) / 0.6, 0.0, 1.0);
      float all_ = a + col.a * (1.0 - a);
      col = vec4((w.rgb * a + col.rgb * col.a * (1.0 - a)) / max(all_, 0.001), all_);
    }
    float dark = clamp((PROGRESS * 15.36 - 13.44) / 1.6, 0.0, 1.0);
    float all_ = 1.0 - (1.0 - col.a) * (1.0 - dark);
    col = vec4(col.rgb * col.a * (1.0 - dark) / max(all_, 0.001), all_);
  }
  fragColor = col;
}
