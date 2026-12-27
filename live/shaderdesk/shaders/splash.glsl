// Autor: KuboShow Live team
// Licencia: MIT
// Título: Splash
// Mando: 1 = Drop size
// Mando: 2 = Rain
// Mando: 3 = Calm down
// Mando: 4 = Caustics
// A lit pool: fingers on the /touch page make ripples and wakes. The water is a height field on a grid four times
// coarser than the picture, kept in the lower left corner of buffer A. After 20 s without fingers a ghost stirs it.
//! comun
uniform vec4 iTouch[8];         // x, y (pixels), pressure, hue of that phone
uniform vec2 iTouchFrom[8];     // where each finger was on the previous frame
const float CELL = 4.0;

vec3 pick(float h) { return clamp(abs(fract(h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
float hash(float n) { return fract(sin(n * 91.7) * 43758.5453); }
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
// r = height, g = height one frame ago, a = seconds since anybody touched (the same in every pixel).
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 px = 1.0 / iResolution.xy;
    vec4 old = texture(iChannel0, fragCoord * px);
    float dt = clamp(iTimeDelta, 0.0, 0.05);
    float held = 0.0;
    for (int i = 0; i < 8; i++) held = max(held, iTouch[i].z);
    float idle = held > 0.0 ? 0.0 : min((iFrame == 0 ? 17.0 : old.a) + dt, 24.0);
    vec2 grid = floor(iResolution.xy / CELL);
    if (any(greaterThan(fragCoord, grid))) {
        fragColor = vec4(0.0, 0.0, 0.0, idle);
        return;
    }
    vec2 lo = vec2(0.5), hi = grid - 0.5;
    float around = texture(iChannel0, clamp(fragCoord - vec2(1.0, 0.0), lo, hi) * px).r
                 + texture(iChannel0, clamp(fragCoord + vec2(1.0, 0.0), lo, hi) * px).r
                 + texture(iChannel0, clamp(fragCoord - vec2(0.0, 1.0), lo, hi) * px).r
                 + texture(iChannel0, clamp(fragCoord + vec2(0.0, 1.0), lo, hi) * px).r;
    float height = (around * 0.5 - old.g) * mix(0.999, 0.972, mando3);
    height = mix(height, around * 0.25, 0.015);
    float size = 1.4 + 3.0 * mando1;                    // cells
    float tick = floor(iTime * (0.4 + 3.0 * mando2));
    for (int i = 0; i < 10; i++) {                      // eight fingers, the ghost and a drop of rain
        vec2 a, b;
        float push;
        if (i < 8) {
            a = iTouchFrom[i] / CELL;
            b = iTouch[i].xy / CELL;
            // A splash while it lands or lifts, then a finger that keeps tapping.
            push = iTouch[i].z * (iTouch[i].z < 0.999 ? 0.8 : 0.16 + 0.24 * sin(iTime * 11.0));
        } else if (i == 8) {
            float t = iTime * 0.55;
            b = grid * vec2(0.5 + 0.36 * sin(t * 1.1) * cos(t * 0.23), 0.5 + 0.34 * sin(t * 1.7 + 1.0));
            a = b;
            push = clamp(idle - 20.0, 0.0, 1.0) * (0.05 + 0.2 * step(0.8, sin(iTime * 5.0)));
        } else {
            b = grid * (0.08 + 0.84 * vec2(hash(tick), hash(tick + 0.37)));
            a = b;
            push = mando2 > 0.0 && fract(iTime * (0.4 + 3.0 * mando2)) < dt * (0.4 + 3.0 * mando2) ? 0.3 : 0.0;
        }
        if (push == 0.0) continue;
        vec2 ab = b - a, ap = fragCoord - a;
        float far = length(ap - ab * clamp(dot(ap, ab) / max(dot(ab, ab), 1e-5), 0.0, 1.0));
        height -= push * max(0.0, 1.0 - far * far / (size * size));
    }
    fragColor = vec4(clamp(height, -2.0, 2.0), old.r, 0.0, idle);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 px = 1.0 / iResolution.xy;
    vec2 cell = fragCoord / CELL;
    vec2 at = clamp(cell, vec2(1.5), floor(iResolution.xy / CELL) - 1.5);
    float left = texture(iChannel0, (at - vec2(1.0, 0.0)) * px).r, right = texture(iChannel0, (at + vec2(1.0, 0.0)) * px).r;
    float down = texture(iChannel0, (at - vec2(0.0, 1.0)) * px).r, up = texture(iChannel0, (at + vec2(0.0, 1.0)) * px).r;
    float height = texture(iChannel0, at * px).r;
    vec2 slope = vec2(right - left, up - down);
    // The tiles and the net of light on the floor, seen through the water.
    vec2 p = fragCoord / iResolution.y;
    vec2 floorAt = p + slope * 0.16;
    vec2 tile = abs(fract(floorAt * 7.0) - 0.5);
    float grout = smoothstep(0.5, 0.45, max(tile.x, tile.y));
    float t = iTime * 0.6;
    float net = sin(floorAt.x * 13.0 + t + 1.7 * sin(floorAt.y * 9.0 - t * 1.3))
              + sin(floorAt.y * 15.0 - t * 0.8 + 1.7 * sin(floorAt.x * 8.0 + t));
    float caustic = pow(max(0.0, 1.0 - 0.6 * abs(net)), 4.0);
    vec3 color = mix(vec3(0.01, 0.09, 0.16), vec3(0.02, 0.30, 0.42), grout);
    color *= 1.15 - 0.55 * length(p - 0.5 * iResolution.xy / iResolution.y);
    color += vec3(0.25, 0.75, 0.70) * caustic * mando4 * 0.7;
    color += vec3(0.20, 0.75, 0.90) * clamp(height, -0.25, 0.9);      // crests bright, troughs dark: rings
    vec3 normal = normalize(vec3(-slope * 3.5, 1.0));
    color += vec3(0.85, 0.95, 1.0) * pow(max(dot(normal, normalize(vec3(-0.35, 0.45, 0.82))), 0.0), 28.0)
             * smoothstep(0.02, 0.25, length(slope));
    for (int i = 0; i < 8; i++) {                       // each phone lights the water in its colour
        if (iTouch[i].z <= 0.0) continue;
        vec2 off = p - iTouch[i].xy / iResolution.y;
        color += pick(iTouch[i].w) * iTouch[i].z * (0.7 * exp(-dot(off, off) / 0.0035) + 0.1 * exp(-dot(off, off) / 0.05));
    }
    fragColor = vec4(color * min(1.0, 0.3 + level), 1.0);
}
