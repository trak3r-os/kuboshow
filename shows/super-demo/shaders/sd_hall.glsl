// A corridor whose floor, ceiling and walls are screens showing the live Amiga picture.
// ch0 = video:captura0 (or a still). Mando: 1 = Beat
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 7.68), 0.0, 1.0)
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec3 pal(float x) { return 0.55 + 0.45 * cos(TAU * (x + hue + vec3(0.0, 0.33, 0.67))); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1;
  p -= vec2(0.14 * sin(t * 0.7), 0.1 * sin(t * 0.53));
  float roll = 0.35 * sin(t * 0.29) + PROGRESS * PROGRESS * 1.2;
  p = mat2(cos(roll), sin(roll), -sin(roll), cos(roll)) * p;
  vec2 q = vec2(p.x * 0.75, p.y);
  bool side = abs(q.x) > abs(q.y);
  float m = max(abs(q.x), abs(q.y)) + 0.0008, z = 0.62 / m;
  float along = side ? p.y / m : p.x * 0.75 / m;                  // -1..1 across the wall
  float wall = side ? (p.x > 0.0 ? 1.0 : 3.0) : (p.y > 0.0 ? 0.0 : 2.0);
  float run = z + t * 1.5;
  vec2 g = vec2(along * 0.5 + 0.5, run / 1.35), id = floor(g), f = fract(g);
  vec2 uv = side ? vec2(p.x > 0.0 ? 1.0 - f.y : f.y, f.x) : vec2(f.x, p.y > 0.0 ? 1.0 - f.y : f.y);
  vec2 in_ = (uv - 0.5) / 0.86 + 0.5;
  float border = max(abs(uv.x - 0.5), abs(uv.y - 0.5));
  vec3 c = vec3(0.012, 0.01, 0.03);
  float h = hash(vec2(id.y, wall));
  if (border < 0.43) {
    vec3 s = textureLod(iChannel0, mix(vec2(0.213, 0.043), vec2(0.853, 0.931), in_), 0.0).rgb;
    float l = dot(s, vec3(0.3, 0.6, 0.1)), grey = 1.0 - smoothstep(0.05, 0.3, max(abs(s.r - s.g), abs(s.g - s.b)));
    s = mix(s, l * pal(h + l * 0.4) * 1.5, grey * 0.8);
    s = mix(s, s * pal(h * 0.8 + 0.1) * 1.7, step(0.45, h) * 0.55);
    c = s * (0.9 + 0.1 * sin(uv.y * 300.0));
  }
  c += pal(h * 0.8 + id.y * 0.07) * exp(-abs(border - 0.455) * 46.0) * (0.75 + 0.55 * k);
  c += pal(0.6) * smoothstep(0.035, 0.0, abs(abs(along) - 1.0)) * 0.9;
  c *= smoothstep(0.03, 0.34, m);
  c += pal(0.5) * exp(-length(p) * 6.0) * (0.8 + 0.4 * k);
  fragColor = vec4(c, 1.0);
}
