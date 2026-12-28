// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Letters
// Mando: 1 = Falling speed
// Mando: 2 = Colour
// Mando: 3 = Letter size
// Mando: 4 = Person light
// Letters rain down and rest on the head and arms of the person: lift your arms and you lift the words.
// Without a cut-out, whatever moves catches the letters and throws them up.
//! comun
const int COLUMNS = 28;
const int WAVES = 6;
// Four lines of 28 characters, 0 = no letter: each wave of letters carries one of them.
const int TEXT[112] = int[112](
    13, 15, 22, 5, 0, 25, 15, 21, 18, 0, 2, 15, 4, 25, 0, 4, 1, 14, 3, 5, 0, 23, 9, 20, 8, 0, 13, 5,
    3, 1, 20, 3, 8, 0, 20, 8, 5, 0, 23, 15, 18, 4, 19, 0, 12, 9, 6, 20, 0, 20, 8, 5, 13, 0, 21, 16,
    18, 1, 9, 19, 5, 0, 25, 15, 21, 18, 0, 1, 18, 13, 19, 0, 20, 15, 0, 20, 8, 5, 0, 14, 9, 7, 8, 20,
    8, 1, 16, 16, 25, 0, 16, 5, 15, 16, 12, 5, 0, 16, 12, 1, 25, 0, 9, 14, 0, 20, 8, 5, 0, 19, 11, 25);
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera
//! iChannel2 = camera:flow
// One pixel per letter: column, wave. r = the height of its centre, a = 1 once it exists.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    ivec2 at = ivec2(fragCoord);
    if (at.x >= COLUMNS || at.y >= WAVES) { fragColor = vec4(0.0); return; }
    float dt = min(iTimeDelta, 0.05);
    float column = float(at.x), wave = float(at.y);
    float rnd = hash(vec2(column + 3.0, wave + 11.0));
    vec4 old = texelFetch(iChannel0, at, 0);
    float y = old.r;
    if (old.a < 0.5) y = 0.4 + wave * 0.18 + 0.05 * rnd;
    float x = (column + 0.5) / float(COLUMNS);
    float tall = iResolution.x / iResolution.y / float(COLUMNS);
    float fall = mix(0.05, 0.32, mando1) * (0.88 + 0.24 * rnd) * (1.0 + 0.5 * iBand1);
    vec2 foot = vec2(x, y - tall * 0.42);
    float solid, deeper;
    if (iCamera.y > 0.5) {
        solid = step(0.5, camera(foot).a);
        deeper = step(0.5, camera(foot - vec2(0.0, fall * dt)).a);
    } else {
        solid = step(0.45, cameraMotion(foot)) * step(0.15, length(cameraFlow(foot)));
        deeper = step(0.45, cameraMotion(foot - vec2(0.0, 0.015)));
    }
    // Letters of one column pile up instead of hiding each other.
    float pile = -1.0;
    for (int w = 0; w < WAVES; w++) {
        if (w == at.y || TEXT[(w % 4) * COLUMNS + at.x] == 0) continue;
        float other = texelFetch(iChannel0, ivec2(at.x, w), 0).r;
        if ((other < y || (other == y && w < at.y)) && y - other < tall) pile = max(pile, other + tall);
    }
    if (solid > 0.5) y += mix(0.55, 1.3, iCamera.y) * dt;
    else if (y < pile) y = min(pile, y + 0.5 * dt);
    else if (deeper < 0.5) y = max(y - fall * dt, pile);
    y = min(y, 1.5);
    if (y < -0.04) y = 1.04 + 0.08 * rnd;
    fragColor = vec4(y, 0.0, 0.0, 1.0);
}
//! pasada Image
//! iChannel0 = buffer:A filtro=cercano
//! iChannel1 = camera
const int GLYPH[27] = int[27](0, 15269425, 16301615, 31491134, 16303663, 32554047, 32554017, 31516222, 18415153, 32641183, 29630758, 18128177, 1082431, 18732593, 18470705, 15255086, 16301089, 15258934, 16301361, 31504911, 32641156, 18400814, 18400580, 18405233, 18157905, 18157700, 32772191);
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float cell = iResolution.x / float(COLUMNS);             // pixels of one column
    int column = clamp(int(fragCoord.x / cell), 0, COLUMNS - 1);
    float size = cell * mix(0.62, 1.12, mando3);
    float dx = (fragCoord.x - (float(column) + 0.5) * cell) / size + 0.5;
    float ink = 0.0, shadow = 0.0;
    vec3 tone = vec3(0.0);
    for (int w = 0; w < WAVES; w++) {
        int letter = TEXT[(w % 4) * COLUMNS + column];
        if (letter == 0) continue;
        float y = texelFetch(iChannel0, ivec2(column, w), 0).r;
        float dy = (fragCoord.y - y * iResolution.y) / size + 0.5;
        if (dy < -0.15 || dy > 1.15) continue;
        vec2 q = vec2(dx, dy) * 5.0;
        float halo = step(abs(dx - 0.5), 0.62) * step(abs(dy - 0.5), 0.62);
        shadow = max(shadow, halo);
        if (q.x < 0.0 || q.x >= 5.0 || q.y < 0.0 || q.y >= 5.0) continue;
        int bit = (GLYPH[letter] >> (int(q.y) * 5 + int(q.x))) & 1;
        if (bit == 1) {
            vec2 d = abs(fract(q) - 0.5);
            ink = 1.0 - 0.3 * smoothstep(0.38, 0.5, max(d.x, d.y));
            vec3 base = 0.55 + 0.45 * cos(6.2831853 * (float(w % 4) * 0.23 + vec3(0.0, 0.33, 0.67)) + 0.6);
            tone = mix(vec3(1.0, 0.98, 0.92), hueShift(base * 1.15), mando2);
        }
    }
    vec4 c = camera(uv);
    vec3 person = c.rgb * c.a * (0.2 + 0.6 * mando4) * mix(0.6, 1.0, iCamera.y);
    vec3 color = person * (1.0 - 0.6 * shadow);
    color = mix(color, tone * (1.0 + 0.25 * iOnset1), ink);
    fragColor = vec4(color * iCamera.x * (0.35 + level), 1.0);
}
