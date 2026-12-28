// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Bricks
// Mando: 1 = Stud size
// Mando: 2 = Relief
// Mando: 3 = Light corner
// Mando: 4 = Baseplate
// You built out of toy bricks in real time: studs, bevels and plastic colours, lit from one corner.
// Move and the bricks rebuild you.
//! iChannel0 = camera

vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
// The box of plastics: the brick is picked by tint and light, without searching a whole list.
vec3 nearest(vec3 c) {
    float high = max(c.r, max(c.g, c.b)), spread = high - min(c.r, min(c.g, c.b));
    if (spread < 0.055 + 0.07 * high)                                           // greys
        return high < 0.20 ? vec3(0.12, 0.12, 0.14) : high < 0.43 ? vec3(0.32, 0.34, 0.37)
             : high < 0.76 ? vec3(0.62, 0.65, 0.68) : vec3(0.95, 0.95, 0.92);
    float h = high == c.r ? (c.g - c.b) / spread : high == c.g ? 2.0 + (c.b - c.r) / spread : 4.0 + (c.r - c.g) / spread;
    float strong = spread / high;
    if (h < -0.35 || h >= 5.0) return h > -1.3 && h < 1.0 ? vec3(0.85, 0.06, 0.05) : vec3(0.95, 0.45, 0.66);
    if (h < 0.30) return high < 0.25 ? vec3(0.22, 0.11, 0.07) : high < 0.42 ? vec3(0.50, 0.05, 0.05) : vec3(0.85, 0.06, 0.05);
    if (h < 1.30) {                                                             // browns, skin, orange, yellow
        if (high < 0.56) return vec3(0.36, 0.18, 0.09);
        if (strong < 0.62) return high > 0.82 && (h > 0.55 || strong < 0.35) ? vec3(0.96, 0.85, 0.57) : vec3(0.82, 0.55, 0.34);
        return h < 0.72 ? vec3(0.98, 0.50, 0.04) : vec3(1.00, 0.82, 0.04);
    }
    if (h < 1.75) return strong > 0.55 && high > 0.55 ? vec3(0.62, 0.82, 0.10) : vec3(0.60, 0.55, 0.36);  // lime, olive
    if (h < 2.75) return strong < 0.32 ? vec3(0.47, 0.60, 0.50)                                 // sage
             : high < 0.40 ? vec3(0.03, 0.28, 0.14) : vec3(0.05, 0.58, 0.22);
    if (h < 3.55) return high > 0.55 ? vec3(0.20, 0.66, 0.92) : vec3(0.06, 0.16, 0.40);
    if (h < 4.35) return high < 0.52 ? vec3(0.06, 0.16, 0.40) : vec3(0.03, 0.32, 0.78);
    return vec3(0.45, 0.18, 0.62);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float px = iResolution.y / 600.0;
    float s = floor(mix(9.0, 27.0, mando1) * px + 0.5);
    vec2 origin = vec2(floor(0.5 * mod(iResolution.x, s)), 0.0);
    vec2 g = (fragCoord - origin) / s;
    vec2 cell = floor(g), f = g - cell;
    // Bricks two studs long, laid with a half step from row to row.
    float left = mod(cell.x + mod(cell.y, 2.0), 2.0);          // 0: the partner is to the right
    vec2 centre = (origin + (cell + 0.5) * s) / iResolution.xy;
    vec4 c = see(centre);
    vec4 mate = see(centre + vec2((left < 0.5 ? s : -s) / iResolution.x, 0.0));

    bool cut = iCamera.y > 0.5;
    bool built = !cut || c.a > 0.45;
    float base = smoothstep(0.55, 0.9, mando4);
    if (!built && base <= 0.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec3 rich = clamp(mix(vec3(dot(c.rgb, vec3(0.299, 0.587, 0.114))), c.rgb, 1.25), 0.0, 1.0);
    vec3 colour = built ? nearest(rich) : vec3(0.05, 0.17, 0.33) * base;
    bool mateBuilt = !cut || mate.a > 0.45;
    vec3 diff = mate.rgb - c.rgb;
    bool joined = built ? mateBuilt && dot(diff, diff) < 0.02 : !mateBuilt;

    float angle = 2.3561945 + (mando3 - 0.5) * 6.2831853;        // half way is the upper left corner
    vec2 light = vec2(cos(angle), sin(angle));
    float relief = 0.25 + 1.5 * mando2;

    // Bevels on the rim of the brick; no rim between the two studs of one brick.
    vec2 d = min(f, 1.0 - f);
    float inner = left < 0.5 ? 1.0 - f.x : f.x;                 // distance to the side of the partner
    if (joined) d.x = 1.0 - inner;                              // only the outer side counts
    float aa = 1.0 / s;
    float shade = 1.0;
    vec2 side = d.x < d.y ? vec2(sign(f.x - 0.5), 0.0) : vec2(0.0, sign(f.y - 0.5));
    float rim = min(d.x, d.y);
    shade += dot(side, light) * 0.42 * relief * smoothstep(0.16, 0.08, rim);
    shade *= 1.0 - 0.65 * smoothstep(0.045 + aa, 0.045 - aa * 0.5, rim);        // the gap

    // The stud: its shadow falls away from the light, its wall turns to it.
    vec2 q = f - 0.5;
    float r = length(q);
    float cast_ = smoothstep(0.31 + 1.5 * aa, 0.31 - aa, length(q + light * 0.13 * relief));
    float stud = smoothstep(0.31 + aa, 0.31 - aa, r);
    shade *= 1.0 - 0.48 * cast_ * (1.0 - stud);
    float facing = dot(q / max(r, 1e-3), light);
    float wall = smoothstep(0.19, 0.27, r);
    float studShade = 1.08 + relief * (0.52 * facing * wall + 0.10 * dot(q, light));
    shade = mix(shade, studShade, stud);
    float gleam = smoothstep(0.12, 0.0, length(q - light * 0.14)) * stud;

    vec3 color = colour * shade + vec3(0.30) * gleam * relief * (built ? 1.0 : base * 0.3);
    if (built) {
        float pick = hash(cell + floor(mod(iTime * 2.0, 64.0)) * 7.1);
        color *= 1.0 + 0.20 * iBand1 + 0.8 * iOnset1 * step(0.86, pick);
    }
    fragColor = vec4(clamp(turnHue(color) * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
