// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera VHS
// Mando: 1 = Colour bleed
// Mando: 2 = Tracking errors
// Mando: 3 = Tape noise
// Mando: 4 = Wobble
// You on a worn home video: colours that smear to the right, a tracking band crawling up the screen,
// white dropouts, a torn and shaking bottom edge and the word PLAY in the corner.
//! iChannel0 = camera

vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float hash(vec2 p) {                                        // of the bits: it stays good after hours of show
    uvec2 q = floatBitsToUint(p);
    uint n = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    n = (n ^ (n >> 16)) * 2246822519u;
    n = (n ^ (n >> 13)) * 3266489917u;
    return float(n >> 8) / 16777216.0;
}
vec3 tape(vec2 uv) { vec4 c = camera(uv); return c.rgb * c.a; }

// A 3 x 5 font: digits, then P L A Y.
const int FONT[14] = int[14](31599, 11415, 29671, 29391, 23497, 31183, 31215, 29266, 31727, 31695,
                             27556, 18727, 11245, 23186);
float glyph(vec2 p, int n) {
    if (p.x < 0.0 || p.x >= 3.0 || p.y < 0.0 || p.y >= 5.0) return 0.0;
    ivec2 q = ivec2(p);
    return float((FONT[n] >> (q.y * 3 + 2 - q.x)) & 1);
}
float osd(vec2 at, float d) {                               // at: in pixels
    float ink = 0.0;
    if (at.x > 46.0 * d || (at.y < iResolution.y - 13.0 * d && at.y > 12.0 * d)) return 0.0;
    vec2 p = floor((at - vec2(36.0 * d / 6.0, iResolution.y - 11.0 * d)) / d);
    for (int i = 0; i < 4; i++) ink += glyph(p - vec2(float(i) * 4.0, 0.0), 10 + i);
    vec2 t = p - vec2(18.0, 0.0);                           // the play triangle
    if (t.x >= 0.0 && t.x < 3.0 && abs(t.y - 2.0) <= 2.0 - t.x) ink += 1.0;
    int s = int(iTime);
    p = floor((at - vec2(36.0 * d / 6.0, 5.0 * d)) / d);
    ink += glyph(p, (s / 3600) % 10) + glyph(p - vec2(6.0, 0.0), (s / 600) % 6) + glyph(p - vec2(10.0, 0.0), (s / 60) % 10)
         + glyph(p - vec2(16.0, 0.0), (s / 10) % 6) + glyph(p - vec2(20.0, 0.0), s % 10);
    ink += float(p.x == 4.0 || p.x == 14.0) * float(p.y == 1.0 || p.y == 3.0);
    return min(ink, 1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float t = iTime;
    float frame = floor(t * 25.0);
    float line = floor(fragCoord.y / 3.0);
    bool cut = iCamera.y > 0.5 || iCamera.x < 0.01;

    // Where this line of the tape really starts.
    float shift = (hash(vec2(line, frame)) - 0.5) * 0.006 * mando4;
    shift += (sin(uv.y * 7.0 + t * 2.3) * 0.5 + sin(uv.y * 31.0 - t * 5.1) * 0.3) * 0.007 * mando4;

    // The tracking band crawls up; a kick on the beat makes it grow.
    float height = 0.02 + 0.12 * mando2 + 0.05 * iOnset1;
    float away = abs(fract(uv.y - t * 0.13) - 0.5);
    float band = smoothstep(height, height * 0.35, away) * step(0.02, mando2);
    shift += band * (0.02 + 0.07 * mando2) * (hash(vec2(floor(fragCoord.y / 5.0), frame + 3.0)) - 0.35);

    // Head switching: the last lines are torn sideways.
    float foot = smoothstep(0.10, 0.0, uv.y);
    shift += foot * foot * (0.10 + 0.05 * sin(t * 3.0)) * mando4 * 1.4;
    shift += foot * (hash(vec2(line, frame + 9.0)) - 0.5) * 0.05 * mando4;

    vec2 p = vec2(uv.x + shift, uv.y);
    float spread = 0.003 + 0.030 * mando1;
    vec3 here = tape(p);
    vec3 before = tape(p - vec2(0.006, 0.0));
    vec3 late = tape(p - vec2(spread, 0.0));
    vec3 later = tape(p - vec2(spread * 2.2, 0.0));

    // Sharp brightness with a halo from the recorder, colour that arrives late.
    float y = lum(here) + (lum(here) - lum(before)) * 0.7 + lum(later) * 0.16;
    vec3 soft = (late * 2.0 + later + before) * 0.25;
    vec3 colour = soft - lum(soft);
    vec3 color = vec3(y) + colour * (1.25 + 0.5 * mando1);
    color.r += lum(late) * 0.10 * mando1;
    color.b += lum(tape(p + vec2(spread * 0.6, 0.0))) * 0.10 * mando1;

    // Noise: grain on the picture, snow in the band, white scratches here and there.
    float grain = hash(floor(fragCoord / vec2(3.0, 2.0)) + vec2(frame * 17.0, frame * 5.0));
    color += (grain - 0.5) * mando3 * 0.28 * (0.15 + clamp(y, 0.0, 1.0));
    float snow = hash(vec2(floor(fragCoord.x / 9.0 + hash(vec2(line, frame)) * 9.0), line + frame * 41.0));
    color = mix(color, vec3(lum(color) * 0.6 + step(0.72, snow) * snow * 0.75), band * 0.75);
    float row = floor(fragCoord.y / 2.0);
    float pick = hash(vec2(row, frame * 1.7));
    if (pick > 1.0 - 0.012 * mando3 - 0.03 * foot * mando4) {
        float start = hash(vec2(row + 1.0, frame)) * 0.9;
        float along = (uv.x - start) / (0.04 + 0.16 * hash(vec2(row + 2.0, frame)));
        if (along > 0.0 && along < 1.0) color += vec3(0.85) * (1.0 - along) * step(0.3, grain);
    }
    color *= 0.86 + 0.14 * sin(fragCoord.y * 2.0944);
    if (!cut) color = color * 0.95 + vec3(0.025, 0.015, 0.045);       // the milky black of a tape
    color = clamp(color, 0.0, 1.0) * mix(0.35, 1.0, iCamera.x);

    float d = max(3.0, floor(6.0 * iResolution.y / 600.0));
    float ink = osd(fragCoord + vec2(shift * iResolution.x * 0.3, 0.0), d);
    float shadow = osd(fragCoord + vec2(-3.0, 3.0), d);
    color *= 1.0 - shadow * 0.8;
    color = mix(color, vec3(0.90, 0.95, 1.0), ink);
    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
