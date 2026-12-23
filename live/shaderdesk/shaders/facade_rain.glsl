// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Rain
// Mando: 1 = Rain
// Mando: 2 = Fall speed
// Mando: 3 = Trails
// Mando: 4 = Splashes
// Water runs down the wall and has to go around the zones: it parts over each one, follows its sides and drips from it.
//! comun
vec3 tint(float v) {
    vec3 water = mix(vec3(0.02, 0.10, 0.30), vec3(0.55, 0.90, 1.0), clamp(v, 0.0, 1.0));
    vec3 other = 0.55 + 0.45 * cos(6.28318 * (hue + vec3(0.0, 0.33, 0.67)));
    return mix(water, other * (0.25 + v), step(0.001, hue) * 0.6);
}
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = contours
// r = water. Every pixel asks where its water came from: straight above, or along the edge of a zone.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    float d = contourDistance(uv);
    float speed = (0.25 + 0.9 * mando2) * (0.65 + 0.7 * hash(vec2(floor(fragCoord.x / 3.0), 7.0)));
    vec2 flow = vec2(0.09 * sin(uv.y * 9.0 + 5.0 * sin(uv.x * 11.0)), -1.0);
    float near = smoothstep(0.07, 0.0, d);
    vec2 n = contourNormal(uv);
    float into = min(dot(flow, n), 0.0);
    flow = normalize(flow - n * into * near + vec2(sign(n.x + 0.001) * near * 0.35 * step(0.6, n.y), 0.0));
    vec2 from = uv - flow * vec2(1.0 / aspect, 1.0) * speed * min(iTimeDelta, 0.05);
    float water = texture(iChannel0, from).r * (0.955 + 0.04 * mando3);
    // New drops: at the top of the wall, and dripping from the lower edge of the zones.
    float tick = floor(iTime * 24.0);
    float column = floor(fragCoord.x / 4.0);
    float drop = step(1.0 - 0.035 * (0.2 + mando1 * (1.0 + 2.0 * iBand1)), hash(vec2(column, tick)));
    water += drop * step(0.985, uv.y);
    float under = step(0.0, d) * step(d, 0.008) * step(n.y, -0.8);
    water += under * step(0.996 - 0.006 * mando1, hash(vec2(column, tick + 91.0))) * 0.9;
    fragColor = vec4(min(water, 1.6) * step(0.0, d), 0.0, 0.0, 1.0);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = contours
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 px = 1.0 / iResolution.xy;
    float water = texture(iChannel0, uv).r;
    float slope = texture(iChannel0, uv + vec2(px.x * 1.5, 0.0)).r - texture(iChannel0, uv - vec2(px.x * 1.5, 0.0)).r;
    float d = contourDistance(uv);
    vec3 edge = contourEdge(uv);
    vec2 n = contourNormal(uv);
    vec3 color = tint(water) * (water * 1.1 + abs(slope) * 0.9);
    // Splashes where the water lands on a zone, and a wet line around it.
    float ledge = smoothstep(0.5, 1.0, n.y) * step(0.0, d);
    float cell = floor(edge.x * edge.z * 40.0), life = fract(iTime * 2.2 + hash(vec2(cell, edge.y)));
    float at = fract(edge.x * edge.z * 40.0) - 0.5;
    float crown = smoothstep(0.012, 0.0, abs(length(vec2(at / 40.0, d)) - life * 0.022)) * (1.0 - life);
    color += tint(1.0) * crown * ledge * mando4 * 1.6;
    color += tint(0.7) * smoothstep(0.006, 0.0, abs(d)) * 0.35;
    color *= step(-0.003, d);
    fragColor = vec4(color * (0.35 + level), 1.0);
}
