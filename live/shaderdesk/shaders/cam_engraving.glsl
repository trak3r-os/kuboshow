// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Engraving
// Mando: 1 = Line spacing
// Mando: 2 = Relief
// Mando: 3 = Guilloche
// Mando: 4 = Paper
// Your portrait engraved like on a banknote: flowing parallel lines that swell where the light is
// and bend over your shape, as if cut by hand with a burin.
//! iChannel0 = camera

vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
// A family of lines at v; `part` of each period is inked. gap in pixels of 600 rows.
float lines(float v, float gap, float part, float px) {
    float d = abs(fract(v / gap) - 0.5) * 2.0;                  // 0 in the middle of a line
    float aa = 1.3 / (gap * px);
    return smoothstep(part + aa, part - aa, d) * smoothstep(0.0, aa, part);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float px = iResolution.y / 600.0;
    vec2 p = fragCoord / px;
    vec2 e = 4.5 * px / iResolution.xy;

    vec4 c = see(uv);
    vec4 a = see(uv + e), b = see(uv - e);
    vec4 k = see(uv + vec2(e.x, -e.y)), d = see(uv + vec2(-e.x, e.y));
    float la = lum(a.rgb) * a.a, lb = lum(b.rgb) * b.a, lk = lum(k.rgb) * k.a, ld = lum(d.rgb) * d.a;
    float sharp = lum(c.rgb) * c.a;
    float soft = 0.2 * (sharp + la + lb + lk + ld);
    float cover = 0.2 * (c.a + a.a + b.a + k.a + d.a);

    bool cut = iCamera.y > 0.5;
    float inside = cut ? smoothstep(0.3, 0.7, c.a) : 1.0;

    // The lines bend with the light of the picture, so they wrap round arms and faces.
    float relief = 4.0 + 32.0 * mando2;
    float v = p.y + relief * soft + (cut ? relief * 0.3 * cover : 0.0)
            + 7.0 * sin(p.x * 0.017 + p.y * 0.009 + iTime * 0.6) + 3.0 * sin(p.x * 0.047 - iTime * 0.9);
    float gap = 5.0 + 9.0 * mando1;
    float light = mix(soft, sharp, 0.85);
    // A cut out figure gets a harder curve: skin shines, eyes and mouth stay dark.
    float tone = smoothstep(0.06, 0.92, light);
    tone = cut ? smoothstep(0.14, 0.64, light) : mix(tone, tone * tone, 0.75);
    float paper = smoothstep(0.52, 0.80, mando4);

    float outline = smoothstep(0.14, 0.34, length(vec2(la - lb, lk - ld)));
    float silhouette = cut ? inside * smoothstep(0.78, 0.56, cover) : 0.0;          // a thin line inside the rim

    // Light ink on the night, or dark ink on paper: there the thick lines are the shadows.
    float amount = paper > 0.5 ? 0.94 - 0.82 * tone : cut ? 0.12 + 0.94 * tone : 0.14 + 0.82 * tone;
    float notch = smoothstep(0.06, 0.20, soft - sharp) * c.a;  // small dark things: eyes, mouth, folds
    amount = mix(amount, paper > 0.5 ? 0.95 : 0.0, notch);
    float ink = lines(v, gap, amount * (0.96 + 0.12 * iBand1), px);
    // A second, slanted cut across the strongest tones.
    float strong = paper > 0.5 ? smoothstep(0.30, 0.10, light) : smoothstep(cut ? 0.78 : 0.62, 0.95, light);
    ink = max(ink, lines(p.x * 0.72 + p.y * 0.38 + relief * soft * 0.6, gap * 0.9, 0.34 * strong, px));
    // The burin also follows the edges of things.
    if (paper <= 0.5 && !cut) {                                 // in a room a dark furrow parts the shapes
        float furrow = smoothstep(0.08, 0.24, length(vec2(la - lb, lk - ld)));
        ink *= 1.0 - 0.9 * furrow * smoothstep(-0.01, 0.04, soft - sharp);     // on the darker side
    } else {
        ink = max(ink, outline * inside * (paper > 0.5 ? 1.0 : 0.30 * (1.0 - notch)));
    }
    ink *= inside;
    ink = max(ink, silhouette);

    // Guilloche: the rosette of fine waving rings behind a portrait.
    float rosette = 0.0;
    float wanted = smoothstep(0.55, 0.95, mando3);
    if (wanted > 0.0) {
        vec2 q = p - 0.5 * iResolution.xy / px;
        float r = length(q), t = atan(q.y, q.x + 1e-4);
        float wave = 11.0 * sin(t * 24.0 + r * 0.045 - iTime * 0.5) + 6.0 * sin(t * 9.0 + iTime * 0.3);
        float twin = 11.0 * sin(t * 24.0 - r * 0.045 + iTime * 0.5) - 6.0 * sin(t * 9.0 + iTime * 0.3);
        rosette = max(lines(r + wave, 26.0, 0.11, px), lines(r + twin, 26.0, 0.11, px));
        rosette *= wanted * smoothstep(70.0, 130.0, r) * smoothstep(360.0, 250.0, r) * (1.0 - inside) * (1.0 - silhouette);
    }

    vec3 bright = vec3(0.50, 1.00, 0.68);
    bright = mix(bright, vec3(0.90, 1.00, 0.90), smoothstep(0.55, 0.95, light));
    vec3 night = bright * (ink + rosette * 0.40 * (1.0 + 0.6 * iBand2 + iOnset1));
    vec3 sheet_ = vec3(0.91, 0.87, 0.72) * (0.96 + 0.04 * sin(p.x * 0.9 + sin(p.y * 0.7) * 2.0));
    vec3 dark = vec3(0.03, 0.20, 0.16);
    vec3 day = mix(sheet_, dark, clamp(ink + rosette * 0.45, 0.0, 1.0));
    vec3 color = mix(night, day, paper);
    fragColor = vec4(clamp(turnHue(color) * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
