// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Glitch
// Mando: 1 = Block size
// Mando: 2 = Smear
// Mando: 3 = Colour split
// Mando: 4 = Bursts
// The digital picture breaks as you move: blocks of you get stuck and are dragged along, colours split
// apart, and on the beat whole rows jump sideways.
//! comun
float hash(vec2 p) {                                        // of the bits: it stays good after hours of show
    uvec2 q = floatBitsToUint(p);
    uint n = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    n = (n ^ (n >> 16)) * 2246822519u;
    n = (n ^ (n >> 13)) * 3266489917u;
    return float(n >> 8) / 16777216.0;
}
vec2 blockPixels() {
    float w = floor(mix(16.0, 72.0, mando1) * iResolution.y / 600.0 + 0.5);
    return vec2(w, floor(w * 0.5));
}
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = camera
//! iChannel2 = camera:flow
// The picture as a bad decoder keeps it: in the blocks that moved, the old frame is pushed along
// instead of being replaced.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 bs = blockPixels();
    vec2 block = floor(fragCoord / bs);
    vec2 mid = (block + 0.5) * bs / iResolution.xy;

    vec4 c = camera(uv);
    vec4 live = vec4(c.rgb * c.a, c.a);
    fragColor = live;
    float moved = smoothstep(0.08, 0.45, cameraMotion(mid));
    if (moved <= 0.0 || iCamera.x < 0.001) return;          // a still block is simply the camera

    float tick = floor(iTime * 5.0 + hash(block) * 5.0);
    if (hash(block + vec2(tick * 1.31, tick * 0.73)) > 0.9 * mando2) return;
    vec2 flow = cameraFlow(mid);
    float speed = length(flow);
    if (speed > 1.5) flow *= 1.5 / speed;
    float dt = clamp(iTimeDelta, 0.0, 0.1);
    vec4 old = texture(iChannel0, uv - flow * dt * 2.6) * 0.995;       // even a stuck block dies in the end
    fragColor = mix(live, old, moved * 0.97);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = camera:flow
vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 bs = blockPixels();
    vec2 block = floor(fragCoord / bs);

    // A burst now and then, and on the beat.
    float slot = floor(iTime * 1.4);
    float inside = fract(iTime * 1.4);
    float burst = step(0.60, hash(vec2(slot, 3.0))) * (1.0 - smoothstep(0.35, 0.75, inside));
    burst = max(burst, iOnset1) * mando4 * 2.0;

    float tick = floor(iTime * 9.0);
    vec2 p = uv;
    // Rows of uneven height jump sideways.
    float row = floor((uv.y + 0.03 * sin(floor(uv.y * 9.0) * 7.0 + slot)) * 17.0);
    float pick = hash(vec2(row, tick));
    float thrown = step(1.0 - 0.45 * min(burst, 1.0), pick);
    if (thrown > 0.0) p.x += (hash(vec2(row + 5.0, tick)) - 0.5) * 0.22 * burst;

    // A few blocks are always in the wrong place.
    float slow = floor(iTime * 2.3 + hash(block.yy) * 3.0);
    vec2 wide = floor(vec2(block.x / 3.0, block.y));
    float lost = step(1.0 - (0.06 + 0.11 * min(burst, 1.0)) * mando4 * 2.0, hash(wide + slow * vec2(3.7, 1.9)));
    if (lost > 0.0) {
        vec2 jump = vec2(floor(hash(wide + slow) * 7.0) - 3.0, floor(hash(wide - slow) * 3.0) - 1.0);
        p += jump * bs / iResolution.xy;
    }

    // The colours come apart along the movement.
    vec2 flow = cameraFlow((block + 0.5) * bs / iResolution.xy);
    float fast = min(length(flow), 1.0);
    vec2 apart = vec2(1.0, 0.0) * (0.006 + 0.028 * fast + 0.018 * burst + 0.012 * thrown) + flow * 0.018;
    apart *= mando3 * 2.0;
    vec4 mid = texture(iChannel0, p);
    vec4 left = texture(iChannel0, p + apart);
    vec4 right = texture(iChannel0, p - apart);
    vec3 color = vec3(left.r, mid.g, right.b);

    // Broken blocks change their channels about; rows get the codec's stripes.
    if (lost > 0.0) color = hash(wide + 7.0) > 0.5 ? color.gbr : color.brg * 1.25;
    if (thrown > 0.0) color *= 0.7 + 0.5 * step(0.5, fract(fragCoord.x / 6.0));
    // Little coloured data blocks where something moves.
    float stirred = smoothstep(0.08, 0.4, fast) * mando4 * 2.0;
    if (stirred > 0.0) {
        vec2 tiny = floor(fragCoord / (bs * 0.5));
        if (hash(tiny + tick * vec2(1.7, 2.9)) > 0.975 - 0.05 * min(burst, 1.0))
            color += stirred * (0.5 + 0.5 * cos(vec3(0.0, 2.1, 4.2) + hash(tiny) * 6.28)) * 0.75;
    }

    color *= 0.90 + 0.10 * step(1.0, mod(fragCoord.y, 3.0));
    fragColor = vec4(hueTurn(color) * (0.35 + level) * iCamera.x, 1.0);
}
