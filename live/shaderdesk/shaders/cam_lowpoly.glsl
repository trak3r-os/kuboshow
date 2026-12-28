// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Low Poly
// Mando: 1 = Triangle size
// Mando: 2 = Facet light
// Mando: 3 = Shimmer
// Mando: 4 = Edge lines
// You folded out of flat coloured triangles, like a paper sculpture that breathes:
// wherever you move, the facets catch the light and sparkle.
// The colour of each triangle is worked out once, in one texel of buffer A; the screen only finds its triangle.
//! comun
vec2 hash2(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(vec2(p.x * p.y, p.x * p.y * 37.71 + p.x));
}
// Corner of the mesh, in cells: every other row is shifted half a cell, and each corner is pushed off its place.
vec2 corner(vec2 id) {
    return id + vec2(0.5 * mod(id.y, 2.0), 0.0) + (hash2(id) - 0.5) * 0.46;
}
vec2 cellSize(float knob, float rows) { return mix(14.0, 44.0, knob) * rows / 600.0 * vec2(1.0, 0.9); }
const vec2 FIRST = vec2(4.0, 3.0);                          // triangle 0, 0 is kept at this texel
//! pasada A
//! iChannel0 = camera
//! iChannel1 = camera:flow
// rgb = colour of the triangle with its light, a = how much of it is figure.
vec4 see(vec2 uv) { return camera(clamp(uv, 0.002, 0.998)); }
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 cell = cellSize(mando1, iResolution.y);
    vec2 id = floor(fragCoord) - FIRST;
    float col = floor(id.x * 0.5), row = id.y, high = id.x - col * 2.0, odd = mod(row, 2.0);
    if (col * cell.x > iResolution.x + cell.x || row * cell.y > iResolution.y + cell.y) {
        fragColor = vec4(0.0);                              // no triangle lives here
        return;
    }
    // The lower triangle of a quad is A C B, the upper one B C D.
    vec2 v0 = high < 0.5 ? corner(vec2(col, row)) : corner(vec2(col + odd, row + 1.0));
    vec2 v1 = corner(vec2(col + 1.0, row));
    vec2 v2 = high < 0.5 ? corner(vec2(col + odd, row + 1.0)) : corner(vec2(col + odd + 1.0, row + 1.0));
    vec2 toUv = cell / iResolution.xy;
    vec2 m = (v0 + v1 + v2) / 3.0;
    vec4 c0 = see(m * toUv);
    vec4 c1 = see(mix(m, v0, 0.55) * toUv), c2 = see(mix(m, v1, 0.55) * toUv), c3 = see(mix(m, v2, 0.55) * toUv);
    float cover = 0.25 * (c0.a + c1.a + c2.a + c3.a);
    vec3 color = (c0.rgb * c0.a * 2.0 + c1.rgb * c1.a + c2.rgb * c2.a + c3.rgb * c3.a) / max(2.0 * c0.a + c1.a + c2.a + c3.a, 0.01);
    float grey = dot(color, vec3(0.299, 0.587, 0.114));
    color = clamp(mix(vec3(grey), color, 1.35) * 1.08, 0.0, 1.0);

    // Every facet leans its own way; a lamp swings slowly and movement makes them flutter.
    vec2 rnd = hash2(id + 17.0);
    float moving = cameraMotion(m * toUv);
    float lamp = abs(fract(rnd.x + iTime * 0.08) - 0.5) * 4.0 - 1.0;                    // -1..1
    float flutter = abs(fract(iTime * (0.8 + 0.8 * rnd.y) + rnd.x * 7.0) - 0.5) * 4.0 - 1.0;  // under 2 a second
    float facet = 1.0 + mando2 * (0.28 * lamp + (high < 0.5 ? 0.08 : -0.08)) + 0.18 * iBand1;
    facet += mando3 * moving * (0.35 + 0.65 * flutter) * (0.3 + 0.5 * rnd.y);
    facet += 0.45 * iOnset1 * step(0.8, rnd.y);
    color *= facet;
    color += vec3(0.20, 0.45, 0.60) * (mando3 * moving * step(0.75, rnd.y) * max(flutter, 0.0));
    fragColor = vec4(color, cover);
}
//! pasada Image
//! iChannel0 = buffer:A filtro=cercano
//! iChannel1 = camera:flow
vec3 turnHue(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float side(vec2 p, vec2 a, vec2 b) { return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x); }

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    bool cut = iCamera.y > 0.5;
    if (cut && cameraSoft(fragCoord / iResolution.xy) < 0.008) {     // far from anybody: black, and free
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec2 cell = cellSize(mando1, iResolution.y);
    vec2 p = fragCoord / cell;
    // The strip between two rows of corners is a chain of triangles: find the one that holds the pixel.
    float row = floor(p.y);
    // The rows are not straight: near an edge the pixel may belong to the strip below or above.
    float up = step(0.5, p.y - row);
    float line = row + up;
    float col = floor(p.x - 0.5 * mod(line, 2.0));
    float over = side(p, corner(vec2(col, line)), corner(vec2(col + 1.0, line)));
    row += up > 0.5 ? step(0.0, over) : -step(over, 0.0);
    float odd = mod(row, 2.0);
    col = floor(p.x - 0.5 * odd);
    // Zigzag of corners along the strip: lower, upper, lower, upper...
    // Even rows: low k is at x=k, high k at x=k+0.5. Odd rows the other way round.
    float shift = odd;                                          // upper index that pairs with the lower one
    vec2 A = corner(vec2(col, row)), B = corner(vec2(col + shift, row + 1.0));
    if (side(p, A, B) > 0.0) {                                  // left of the first edge
        col -= 1.0;
        A = corner(vec2(col, row));
        B = corner(vec2(col + shift, row + 1.0));
    }
    vec2 C = corner(vec2(col + 1.0, row));                      // next lower corner
    vec2 D = corner(vec2(col + shift + 1.0, row + 1.0));        // next upper corner
    if (side(p, C, D) < 0.0) {                                  // right of the last edge: one quad further
        col += 1.0;
        A = C;
        B = D;
        C = corner(vec2(col + 1.0, row));
        D = corner(vec2(col + shift + 1.0, row + 1.0));
    }
    // The quad A-C (below) B-D (above) is two triangles, cut along B-C.
    bool low = side(p, C, B) > 0.0;
    vec2 v0 = low ? A : B, v1 = C, v2 = low ? B : D;
    vec2 id = vec2(col * 2.0 + (low ? 0.0 : 1.0), row);

    vec4 tri = texelFetch(iChannel0, ivec2(id + FIRST), 0);
    if (cut && tri.a < 0.30) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec3 color = tri.rgb;

    // Fine lighter creases along the sides.
    vec2 e0 = v1 - v0, e1 = v2 - v1, e2 = v0 - v2;
    float d = min(min(abs(side(p, v0, v1)) / length(e0), abs(side(p, v1, v2)) / length(e1)),
                  abs(side(p, v2, v0)) / length(e2)) * cell.x * 600.0 / iResolution.y;
    float crease = smoothstep(1.6, 0.4, d);
    color = mix(color, color * 1.5 + 0.06, crease * mando4);
    color *= cut ? smoothstep(0.30, 0.45, tri.a) : 1.0;
    fragColor = vec4(clamp(turnHue(color) * (0.3 + level), 0.0, 1.0) * iCamera.x, 1.0);
}
