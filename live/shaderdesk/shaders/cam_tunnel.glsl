// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Tunnel
// Mando: 1 = Speed
// Mando: 2 = Size of each step
// Mando: 3 = Turn
// Mando: 4 = Colour shift
// An endless tunnel: copies of the person sink, turning and changing colour, into their own chest.
//! comun
float period() { return 0.9 * pow(0.1, mando1); }                 // seconds between two copies
// Where the previous copy was: `part` 1 is one whole step, smaller copies are deeper.
vec2 deeper(vec2 uv, float part) {
    float aspect = iResolution.x / iResolution.y;
    vec2 centre = vec2(0.5, 0.56);
    float scale = pow(mix(0.55, 0.88, mando2), part);
    float angle = ((mando3 - 0.5) * 0.9 + 0.11) * part;
    vec2 p = (uv - centre) * vec2(aspect, 1.0);
    p = mat2(cos(angle), -sin(angle), sin(angle), cos(angle)) * p / scale;
    return p / vec2(aspect, 1.0) + centre;
}
float within(vec2 q) { return step(0.0, q.x) * step(q.x, 1.0) * step(0.0, q.y) * step(q.y, 1.0); }
// The person now, in a thin frame. rgb is already multiplied by the cover a.
vec4 present(vec2 uv, vec4 c) {
    vec4 me = vec4(c.rgb * c.a, c.a);                  // without a cut-out, all of the camera's picture
    vec2 px = min(uv, 1.0 - uv) * iResolution.xy;
    float frame = step(min(px.x, px.y), 7.0) * iCamera.x;
    return mix(me, vec4(0.1, 0.75, 1.0, 1.0), frame);
}
//! pasada A
//! iChannel0 = buffer:A
//! iChannel1 = camera
// rgb = all the copies, a = what they cover. The pixel in the corner remembers the last one taken.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float tick = mod(floor(iTime / period()), 1000.0);
    bool take = texelFetch(iChannel0, ivec2(0), 0).r != tick || iFrame == 0;
    if (ivec2(fragCoord) == ivec2(0)) { fragColor = vec4(tick, 0.0, 0.0, 0.0); return; }
    if (!take) { fragColor = texelFetch(iChannel0, ivec2(fragCoord), 0); return; }

    vec2 q = deeper(uv, 1.0);
    vec4 old = texture(iChannel0, q) * within(q) * step(2.5, max(q.x * iResolution.x, q.y * iResolution.y));
    // Each time deeper: the colours turn and lose a little light.
    float angle = (mando4 - 0.5) * 2.4 + 0.9;
    const vec3 grey = vec3(0.57735);
    old.rgb = max(old.rgb * cos(angle) + cross(grey, old.rgb) * sin(angle) + grey * dot(grey, old.rgb) * (1.0 - cos(angle)), 0.0);
    old.rgb = min(old.rgb, vec3(1.0)) * 0.93;
    old.a = max(old.a - 0.04, 0.0);
    old.rgb *= step(0.001, old.a);

    vec4 me = present(uv, camera(uv));
    // A dark rim round every deeper copy, to tell it from the one behind.
    float rim = 0.0;
    if (old.a < 0.5) {
        vec2 r = deeper(uv + vec2(5.0 / iResolution.x, 0.0), 1.0), s = deeper(uv - vec2(0.0, 5.0 / iResolution.y), 1.0);
        vec2 l = deeper(uv - vec2(5.0 / iResolution.x, 0.0), 1.0);
        rim = max(max(texture(iChannel0, r).a * within(r), texture(iChannel0, l).a * within(l)), texture(iChannel0, s).a * within(s));
    }
    me.rgb *= 1.0 - 0.85 * rim;
    me.a = max(me.a, rim * 0.9);
    fragColor = old + me * (1.0 - old.a);
}
//! pasada Image
//! iChannel0 = buffer:A
//! iChannel1 = camera
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    // Between two copies the stored ones glide inwards, so that the fall never stops.
    float part = fract(iTime / period());
    vec2 q = deeper(uv, part);
    vec4 copies = texture(iChannel0, q) * within(q) * step(2.5, max(q.x * iResolution.x, q.y * iResolution.y));
    vec4 me = present(uv, camera(uv));
    vec3 color = copies.rgb + me.rgb * (1.0 - copies.a);
    color *= 1.0 + 0.3 * iOnset1;
    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
