// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Neon
// Mando: 1 = Tube width
// Mando: 2 = Glow
// Mando: 3 = Flicker
// Mando: 4 = Gas colours
// You bent out of neon tube: one colour round your outline, another for your features,
// with a soft halo on the dark wall and a tube that sometimes stutters.
//! pasada A
//! iChannel0 = camera
//! iChannel1 = buffer:A filtro=lineal
// r, g = the two sets of tubes; b, a = their halo, which spreads a little more every frame.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float px = iResolution.y / 600.0;
    vec2 e = (1.3 + 3.4 * mando1) * px / iResolution.xy;
    vec4 a = camera(clamp(uv + e, 0.002, 0.998)), b = camera(clamp(uv - e, 0.002, 0.998));
    vec4 c = camera(clamp(uv + vec2(e.x, -e.y), 0.002, 0.998)), d = camera(clamp(uv + vec2(-e.x, e.y), 0.002, 0.998));
    const vec3 y = vec3(0.299, 0.587, 0.114);
    float la = dot(a.rgb, y) * a.a, lb = dot(b.rgb, y) * b.a, lc = dot(c.rgb, y) * c.a, ld = dot(d.rgb, y) * d.a;
    vec2 g = vec2(la + lc - lb - ld, la + ld - lb - lc);         // change of light to the right and upwards
    vec2 tubes;
    if (iCamera.y > 0.5) {
        vec2 ga = vec2(a.a + c.a - b.a - d.a, a.a + d.a - b.a - c.a);
        float outline = smoothstep(0.45, 1.05, length(ga));
        float inside = smoothstep(0.55, 0.95, min(min(a.a, b.a), min(c.a, d.a)));
        tubes = vec2(outline, smoothstep(0.20, 0.44, length(g)) * inside);
    } else {
        // A whole room: upright tubes in one gas, lying ones in the other.
        float line = smoothstep(0.19, 0.44, length(g));
        float upright = smoothstep(0.7, 1.4, abs(g.x) / max(abs(g.y), 1e-4));
        tubes = vec2(line * upright, line * (1.0 - upright));
    }
    vec2 s = 4.5 * px / iResolution.xy;
    vec4 n = texture(iChannel1, uv + vec2(s.x, 0.0)) + texture(iChannel1, uv - vec2(s.x, 0.0))
           + texture(iChannel1, uv + vec2(0.0, s.y)) + texture(iChannel1, uv - vec2(0.0, s.y));
    vec4 before = texture(iChannel1, uv);
    tubes = max(tubes, before.rg * 0.30 - 0.02);                   // the gas fades out, very fast
    vec2 halo = iFrame < 2 ? tubes * 0.3 : clamp(n.ba * 0.25 * 0.86 + tubes * 0.24, 0.0, 1.0);
    fragColor = vec4(tubes, halo);
}
//! pasada Image
//! iChannel0 = buffer:A filtro=lineal
float hash(float n) { return fract(sin(n * 91.345) * 4758.5453); }
vec3 gas(float h) { return clamp(abs(fract(h + vec3(0.0, 0.6667, 0.3333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float px = iResolution.y / 600.0;
    vec2 s = 11.0 * px / iResolution.xy;
    vec4 t = texture(iChannel0, uv);
    vec2 wide = texture(iChannel0, uv + s).ba + texture(iChannel0, uv - s).ba
              + texture(iChannel0, uv + vec2(s.x, -s.y)).ba + texture(iChannel0, uv + vec2(-s.x, s.y)).ba;
    vec2 halo = t.ba * 0.75 + wide * 0.30;

    // Now and then one stretch of one tube stutters, never faster than a few times a second.
    float spell = floor(mod(iTime / 1.6, 512.0));
    vec2 spot = vec2(0.25 + 0.5 * hash(spell + 3.0), 0.15 + 0.7 * hash(spell + 7.0));
    float here = smoothstep(0.24, 0.16, length((uv - spot) * vec2(1.3, 1.0)));
    float out_ = step(0.55, hash(floor(mod(iTime * 5.0, 1024.0)))) * step(0.3, hash(spell));
    float dim = 1.0 - here * out_ * min(1.0, mando3 * 1.6);
    float which = step(0.5, hash(spell + 11.0));
    vec2 power = vec2(mix(dim, 1.0, which), mix(1.0, dim, which));
    float hum = 0.96 + 0.04 * sin(iTime * 40.0 + uv.y * 30.0) * mando3;
    power *= hum * (1.0 + 0.3 * vec2(iBand1, iBand3) + 0.35 * vec2(iOnset1, iOnset3));

    float h = mando4 - 0.5 + hue - 0.5;
    vec3 one = gas(fract(0.52 + h)), two = gas(fract(0.90 + h));
    one = mix(one, vec3(1.0), 0.06);
    two = mix(two, vec3(1.0), 0.06);
    vec2 tube = t.rg * power;
    vec2 glow = halo * power * (0.1 + 1.4 * mando2);
    vec3 color = one * (tube.x * 1.05 + glow.x) + two * (tube.y * 0.85 + glow.y * 0.65);
    color += vec3(0.85) * (smoothstep(0.7, 1.0, tube.x) * 0.75 + smoothstep(0.7, 1.0, tube.y) * 0.65);
    fragColor = vec4(clamp(color * (0.3 + level), 0.0, 1.0), 1.0);
}
