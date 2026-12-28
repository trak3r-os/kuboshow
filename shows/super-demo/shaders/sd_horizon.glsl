// Synth sunset: striped sun, neon mountains, a grid to the horizon and a ball that bounces on the beat.
// Mando: 1 = Beat
// Mando: 2 = Ball
//! iChannel0 = textura:circuitos
// seconds of this scene so far: the desk counts iFrame from 0 when a layer's shader starts (30 frames a second)
#define PROGRESS clamp(float(iFrame) / (30.0 * 15.36), 0.0, 1.0)
#define TAU 6.28318
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(float x) { float i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f); return mix(hash(vec2(i, 1.0)), hash(vec2(i + 1.0, 1.0)), f); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
  vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y; float t = iTime, k = mando1 * mando1, hz = -0.16;
  float px = 2.0 / iResolution.y;
  vec3 c;
  if (p.y > hz) {
    float h = p.y - hz;
    c = mix(vec3(1.0, 0.45, 0.22), vec3(0.72, 0.08, 0.45), smoothstep(0.0, 0.3, h));
    c = mix(c, vec3(0.16, 0.03, 0.34), smoothstep(0.22, 0.7, h));
    c = mix(c, vec3(0.015, 0.008, 0.09), smoothstep(0.6, 1.15, h));
    vec2 g = p * 26.0, id = floor(g); float s = hash(id);
    c += vec3(0.8, 0.85, 1.0) * step(0.93, s) * smoothstep(0.16, 0.03, length(fract(g) - 0.5)) * smoothstep(0.35, 0.8, h) * (0.6 + 0.4 * sin(t * 2.0 + s * 90.0));
    vec2 sc = p - vec2(0.0, 0.25 + 0.12 * PROGRESS); float d = length(sc) - 0.56;
    float cut = step(sc.y, 0.12) * step(fract(sc.y * 11.0 + t * 0.45), smoothstep(0.14, -0.55, sc.y) * 0.62);
    vec3 sun = mix(vec3(1.0, 0.16, 0.52), vec3(1.0, 0.92, 0.35), smoothstep(-0.45, 0.45, sc.y));
    c = mix(c, sun, smoothstep(px, -px, d) * (1.0 - cut));
    c += vec3(1.0, 0.3, 0.45) * exp(-max(d, 0.0) * 5.5) * (0.22 + 0.12 * k) * step(0.0, d);
    for (int i = 0; i < 2; i++) {
      float f = float(i), x = p.x * (2.1 + f * 1.4) + t * (0.05 + 0.09 * f) + f * 17.0;
      float ridge = (vn(x) * 0.65 + vn(x * 2.7) * 0.35) * (0.46 - 0.2 * f) * smoothstep(0.05, 0.75, abs(p.x) + 0.12) + 0.03 - 0.03 * f;
      float m = h - ridge;
      c = mix(c, mix(vec3(0.13, 0.02, 0.24), vec3(0.035, 0.005, 0.09), f), smoothstep(px, -px, m));
      c += mix(vec3(0.95, 0.15, 0.75), vec3(0.1, 0.85, 1.0), f) * exp(-abs(m) * 130.0) * (0.75 + 0.35 * k);
    }
  } else {
    float d = hz - p.y, z = 0.42 / (d + 0.004);
    vec2 g = vec2(p.x * z, z + t * 2.1);
    vec2 w = vec2(z * px * 1.3, z * z * px * 2.6);
    vec2 l = abs(fract(g + 0.5) - 0.5);
    float lines = max(smoothstep(0.035 + w.x, 0.0, l.x - 0.008) * clamp(1.0 - w.x, 0.0, 1.0), smoothstep(0.035 + w.y, 0.0, l.y - 0.008) * clamp(1.0 - w.y, 0.0, 1.0));
    c = vec3(0.04, 0.0, 0.1) + vec3(0.45, 0.02, 0.32) * exp(-d * 6.0);
    c += mix(vec3(0.1, 0.85, 1.0), vec3(1.0, 0.2, 0.75), smoothstep(0.1, 0.8, d)) * lines * (0.8 + 0.5 * k);
    c += vec3(1.0, 0.45, 0.35) * exp(-abs(p.x) * 4.5) * (0.5 + 0.5 * sin(z * 7.0 + t * 9.0)) * exp(-d * 2.2) * 0.55;
  }
  c += vec3(1.0, 0.35, 0.6) * exp(-abs(p.y - hz) * 60.0) * 0.55;
  if (mando2 > 0.5) {   // the ball: one bounce per beat, spinning on a tilted axis
    float x = 1.0 - mando1, air = 4.0 * x * (1.0 - x), sq = 1.0 - 0.14 * exp(-air * 14.0);
    vec2 bc = vec2(0.82 * sin(t * 0.55), -0.6 + 0.58 * air);
    vec2 sh = (p - vec2(bc.x, -0.83)) / vec2(0.27 - 0.09 * air, 0.05);
    c *= 1.0 - 0.6 * smoothstep(1.0, 0.3, length(sh));
    vec2 q = (p - bc) / (vec2(2.0 - sq, sq) * 0.23); float rr = dot(q, q);
    if (rr < 1.05) {
      vec3 n = vec3(q, sqrt(max(1.0 - rr, 0.0)));
      float ta = 0.35; vec2 nr = mat2(cos(ta), sin(ta), -sin(ta), cos(ta)) * n.xy;
      float lon = atan(nr.x, n.z) + t * 2.6, lat = asin(clamp(nr.y, -1.0, 1.0));
      float chk = mod(floor(lon * 2.5465) + floor(lat * 2.5465), 2.0);
      vec3 b = mix(vec3(0.95, 0.96, 1.0), vec3(0.92, 0.05, 0.16), chk);
      float dif = max(dot(n, normalize(vec3(-0.45, 0.65, 0.6))), 0.0);
      b = b * (0.22 + 0.85 * dif) + pow(dif, 24.0) * 0.7 + vec3(0.2, 0.7, 1.0) * pow(1.0 - n.z, 3.0) * 0.9;
      c = mix(c, b, smoothstep(1.02, 0.96, sqrt(rr)));
    }
  }
  fragColor = vec4(c, 1.0);
}
