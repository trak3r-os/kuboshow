// Amiga Live: the Amiga's own picture nearly full screen, in a thin frame of copper bars. ch0 = the capture card.
// Mando: 1 = Beat
//! iChannel0 = textura:circuitos
#define T (float(iFrame) / 30.0)
vec3 pal(float x) { return 0.55 + 0.45 * cos(6.28318 * (x + hue + vec3(0.0, 0.33, 0.67))); }

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 uv = fragCoord / iResolution.xy, s = vec2(uv.x * 800.0, (1.0 - uv.y) * 600.0);
  vec2 q = (s - vec2(14.0, 11.0)) / vec2(772.0, 578.0);
  vec3 col;
  if (q.x >= 0.0 && q.x <= 1.0 && q.y >= 0.0 && q.y <= 1.0) {
    // the Amiga inside the 16:9 picture of the capture card, with crisp big pixels
    vec2 ts = vec2(textureSize(iChannel0, 0));
    vec2 px = mix(vec2(0.213, 0.043), vec2(0.853, 0.931), vec2(q.x, 1.0 - q.y)) * ts - 0.5;
    vec2 f = clamp((fract(px) - 0.5) * 1.7 + 0.5, 0.0, 1.0);
    col = textureLod(iChannel0, (floor(px) + f + 0.5) / ts, 0.0).rgb;
    col *= 0.96 + 0.04 * sin(s.y * 2.1);
  } else {
    vec2 d = max(abs(s - vec2(400.0, 300.0)) - vec2(386.0, 289.0), 0.0);
    float out_ = max(d.x, d.y), k = mando1 * mando1;
    float run = s.y / 46.0 + (s.x < 400.0 ? -s.x : s.x) / 300.0 - T * 0.8;
    float bar = 0.45 + 0.55 * sin(fract(run * 3.0) * 3.14159);
    col = pal(floor(run * 3.0) * 0.09) * bar * (0.8 + 0.4 * k) * smoothstep(13.0, 3.0, out_);
    col += vec3(0.9) * smoothstep(2.5, 0.5, abs(out_ - 2.0));
  }
  fragColor = vec4(col, 1.0);
}
