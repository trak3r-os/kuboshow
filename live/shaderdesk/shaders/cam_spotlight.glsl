// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Spotlight
// Mando: 1 = Beam movement
// Mando: 2 = Beam width
// Mando: 3 = Floor reflection
// Mando: 4 = Haze
// A concert stage: coloured beams sweep from above, pools of light run over a shiny floor and the
// person, lit by them, is reflected in it.
//! iChannel0 = camera

// The Hue control as one matrix for the three lamps: 0.5 leaves the colours alone.
mat3 hueTurn() {
    float angle = (hue - 0.5) * 6.2831853, c = cos(angle), s = sin(angle) * 0.57735, k = (1.0 - c) / 3.0;
    return mat3(c + k, k + s, k - s,   k - s, c + k, k + s,   k + s, k - s, c + k);
}

const float FLOOR = 0.19;

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y);
    bool cut = iCamera.y > 0.5;
    bool ground = p.y < FLOOR;

    // Where this pixel is on the person: standing above the floor line, mirrored under it.
    float scale = 0.80;
    float height = ground ? (FLOOR - uv.y) * 1.25 : uv.y - FLOOR;
    vec2 s = vec2((uv.x - 0.5) / scale + 0.5, height / scale + 0.02);
    if (ground) s.x += 0.006 * sin(uv.y * 190.0 + iTime * 2.5) * (FLOOR - uv.y) / FLOOR;

    vec4 c = camera(s);
    float body = cut ? c.a : step(0.001, c.a) * smoothstep(0.62, 0.42, abs(s.x - 0.5)) * smoothstep(1.02, 0.80, s.y);
    body *= step(0.0, s.y);

    vec3 beams = vec3(0.0), lit = vec3(0.0), pools = vec3(0.0);
    vec3 left_ = vec3(0.0), right_ = vec3(0.0);
    mat3 paints = hueTurn() * mat3(1.0, 0.08, 0.35,   0.10, 0.50, 1.0,   1.0, 0.62, 0.08);
    for (int i = 0; i < 3; i++) {
        float n = float(i);
        vec3 paint = max(paints[i], 0.0);
        float power = 0.9 + 0.5 * (i == 0 ? iBand1 : i == 1 ? iBand2 : iBand3);
        vec2 lamp = vec2((n - 1.0) * aspect * 0.37, 1.07);
        float swing = sin(iTime * (0.25 + 1.3 * mando1) * (1.0 + 0.13 * n) + n * 2.4);
        float reachX = swing * (0.18 + 0.36 * min(mando1 * 2.0, 1.0)) - (n - 1.0) * 0.14;
        vec2 way = normalize(vec2(reachX, FLOOR * 0.55) - lamp);
        vec2 v = p - lamp;
        float along = max(dot(v, way), 0.0), across = abs(v.x * way.y - v.y * way.x);
        float wide = 0.012 + along * (0.040 + 0.13 * mando2);
        beams += paint * smoothstep(wide, wide * 0.25, across) * power * (1.0 - 0.35 * min(along, 1.0));
        // The lamp itself.
        vec2 bulb = p - vec2(lamp.x, 0.985);
        beams += (paint * 0.8 + 0.3) * max(0.0, 1.0 - dot(bulb, bulb) * 900.0) * 1.3;
        if (body > 0.0) {
            lit += paint * smoothstep(wide * 2.8, wide * 0.3, across) * power;
            // Which side the light comes from, for the edges of the figure.
            if (lamp.x < p.x) left_ += paint * power; else right_ += paint * power;
        }
        if (ground) {
            vec2 spot = (p - vec2(reachX, FLOOR * 0.55)) / vec2(0.08 + 0.22 * mando2, 0.032 + 0.05 * mando2);
            pools += paint * smoothstep(1.25, 0.35, length(spot)) * power;
        }
    }

    float haze = 0.5 + 0.3 * sin(p.x * 9.0 - iTime * 0.5 + sin(p.y * 7.0 + iTime * 0.3) * 1.5)
                     + 0.2 * sin(p.y * 13.0 - p.x * 6.0 - iTime * 0.7);
    vec3 color = beams * (0.22 + mando4 * (0.10 + 0.56 * haze));
    if (ground) color = color * 0.30 + pools * 0.62 * smoothstep(FLOOR, FLOOR - 0.025, p.y);
    color *= 0.35 + 0.65 * iCamera.x;

    vec3 skin = vec3(0.0);
    if (body > 0.0) {
        skin = c.rgb * (vec3(cut ? 0.68 : 0.32) + lit * (cut ? 0.70 : 0.95));
        if (cut) {
            float e = 0.010 / aspect;
            skin += (left_ * max(c.a - camera(s - vec2(e, 0.0)).a, 0.0)
                   + right_ * max(c.a - camera(s + vec2(e, 0.0)).a, 0.0)) * 0.55;
        }
        skin = min(skin, vec3(1.0));
    }

    if (ground) {
        float mirror_ = mando3 * 0.95 * smoothstep(0.0, FLOOR * 1.3, uv.y + 0.02);
        color = mix(color, skin * 0.75, body * mirror_);
        color += vec3(0.20, 0.22, 0.30) * exp(-(FLOOR - p.y) * 260.0) * iCamera.x;     // the edge of the stage
    } else color = mix(color, skin, body);

    fragColor = vec4(color, 1.0);
}
