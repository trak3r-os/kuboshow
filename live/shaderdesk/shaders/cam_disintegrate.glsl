// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Disintegrate
// Mando: 1 = Amount
// Mando: 2 = Wind
// Mando: 3 = Grain size
// Mando: 4 = Cycle speed
// The person breaks into squares that the wind blows away as glowing embers, and then they come back,
// each time towards the other side. With knob 4 all the way down, knob 1 does it by hand.
//! iChannel0 = camera

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}

const float SWEEP = 0.85, LIFE = 0.75;

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;

    // How far the front has gone: whole, blowing away, gone, coming back.
    float period = mix(18.0, 5.0, mando4);
    float turn = iTime / period, u = fract(turn);
    float phase = smoothstep(0.14, 0.56, u) * (1.0 - smoothstep(0.66, 0.93, u));
    bool hand = mando4 < 0.03;
    float progress = hand ? mando1 * 1.7 : phase * (0.35 + 1.5 * mando1) + 0.12 * iOnset1 * step(0.01, phase);
    float side = !hand && mod(floor(turn), 2.0) > 0.5 ? -1.0 : 1.0;

    // Work as if the wind always blew to the right.
    vec2 w = vec2(side > 0.0 ? uv.x : 1.0 - uv.x, uv.y);
    float grain = 0.010 + 0.040 * mando3;
    vec2 cells = vec2(aspect, 1.0) / grain;

    // The part that still holds together.
    float tile = hash(floor(w * cells) + 17.0);
    float layer = floor(tile * 4.0);
    float age = progress - SWEEP * (1.0 - w.x) - 0.07 * layer - 0.05 * fract(tile * 4.0) * step(0.001, progress);
    vec3 color = vec3(0.0);
    if (age <= 0.0) {
        vec4 c = camera(uv);
        float ember = smoothstep(-0.09, 0.0, age) * step(0.001, progress);
        color = mix(c.rgb, vec3(1.0, 0.45, 0.05) + c.rgb * 0.5, ember * 0.85) * c.a;
    }

    // Four swarms of squares, each with its own wind.
    float gust = 0.25 + 1.1 * mando2;
    for (int i = 0; i < 4; i++) {
        float n = float(i);
        float speed_ = gust * (0.45 + 0.17 * mod(n * 3.0, 4.0));
        float late = 0.07 * n;
        // Where the square that is now here started: age depends only on x, so it has an exact answer.
        vec2 s;
        s.x = (w.x - speed_ * (progress - SWEEP - late)) / (1.0 + SWEEP * speed_);
        float old = progress - SWEEP * (1.0 - s.x) - late;
        if (old <= 0.0 || old >= LIFE) continue;
        s.y = w.y - old * (0.06 + 0.13 * n) * gust - 0.030 * sin(old * 9.0 + n * 1.7 + iTime * 2.5) * min(old * 4.0, 1.0);
        vec2 cell = floor(s * cells);
        float h = hash(cell + 17.0);
        if (floor(h * 4.0) != n) continue;
        vec2 f = fract(s * cells) - 0.5;
        f.x *= 1.0 + SWEEP * speed_;                        // squares stay square in the air
        float life = old / LIFE;
        float half_ = 0.52 * (1.0 - life * life) * (0.7 + 0.3 * fract(h * 7.0));
        if (max(abs(f.x), abs(f.y)) > half_) continue;
        vec2 from = (cell + 0.5 + vec2(f.x, f.y) * 0.6) / cells;
        if (side < 0.0) from.x = 1.0 - from.x;
        vec4 c = camera(from);
        if (c.a < 0.5) continue;
        vec3 ember = hueShift(mix(vec3(1.0, 0.75, 0.20), vec3(1.0, 0.12, 0.02), life));
        float heat = smoothstep(0.02, 0.40, old);
        color = mix(c.rgb, ember * (0.85 + 0.5 * step(0.8, fract(h * 13.0 + iTime))), heat * 0.85) * (1.0 - 0.35 * life);
    }
    fragColor = vec4(color, 1.0);
}
