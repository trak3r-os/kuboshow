// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Fire
// Mando: 1 = Flame height
// Mando: 2 = Turbulence
// Mando: 3 = Embers
// Mando: 4 = Wall glow
// Flames climb out of every window and lick up the wall, bending around the openings above them.
// The frames glow warm and a few bright embers rise through the heat.
//! comun
float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
               mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
//! pasada A
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = contours
// r = heat. Every pixel asks where its heat came from: from below, with a sideways wobble,
// bent along the edge when a zone is in the way.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float dt = min(iTimeDelta, 0.05);
    float d = contourDistance(uv);
    vec3 edge = contourEdge(uv);
    vec2 n = contourNormal(uv);

    // Upward flow with a turbulent sideways wobble that itself rises.
    float turb = 0.15 + 0.85 * mando2;
    float wob = turb * (1.6 * (noise(vec2(p.x * 7.0, p.y * 5.0 - iTime * 2.5)) - 0.5)
                       + 0.35 * sin(p.y * 23.0 + p.x * 9.0 + iTime * 6.0));
    vec2 flow = vec2(wob, 1.0);

    // Near a zone the flow is bent along the edge, so the heat goes around instead of entering.
    float near = smoothstep(0.09, 0.0, d) * step(0.0, d);
    vec2 tang = vec2(-n.y, n.x);
    float into = min(dot(flow, n), 0.0);
    float side = dot(flow, tang) + 0.5 * sin(edge.x * edge.z * 19.0 + edge.y * 6.28);
    flow = normalize(flow - n * into * near
                     + tang * sign(side) * near * 0.8 * step(into, -0.01) + vec2(0.0, 0.02));

    vec2 from = uv - flow * vec2(1.0 / aspect, 1.0) * (0.22 + 0.36 * mando1) * dt;
    float heat = texture(iChannel0, from).r;

    // Cool and shrink while rising; flame height sets how long the heat lives.
    heat = max(heat * pow(mix(0.10, 0.42, mando1), dt) - 0.03 * dt, 0.0);

    // Birth in a thin band along each contour, strongest on upward-facing edges,
    // with a noise that travels along the edge.
    float band = smoothstep(0.03, 0.0, abs(d));
    float up = mix(0.12, 1.0, smoothstep(-0.2, 0.8, n.y));
    float flick = noise(vec2(edge.x * edge.z * 22.0 - iTime * 3.0, edge.y * 11.0));
    heat += band * up * (0.35 + 0.65 * flick) * (0.8 + 1.2 * iBand1 + 1.5 * iOnset1) * dt * 11.0;

    fragColor = vec4(min(heat, 1.6) * step(-0.03, d), 0.0, 0.0, 1.0);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = contours
// Heat to colour: black, deep red, orange, yellow, white.
vec3 fireColor(float h) {
    vec3 c = mix(vec3(0.0), vec3(0.30, 0.015, 0.0), smoothstep(0.02, 0.30, h));
    c = mix(c, vec3(1.0, 0.25, 0.02), smoothstep(0.25, 0.60, h));
    c = mix(c, vec3(1.0, 0.75, 0.15), smoothstep(0.55, 0.95, h));
    c = mix(c, vec3(1.0, 0.97, 0.85), smoothstep(0.90, 1.40, h));
    return c;
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);
    float heat = texture(iChannel0, uv).r;
    // Tongues: rising noise cuts the smooth heat into separate flames.
    float tongue = noise(vec2(p.x * 21.0, p.y * 9.0 - iTime * 3.4)) * 0.65
                 + noise(vec2(p.x * 47.0, p.y * 19.0 - iTime * 5.5)) * 0.35;
    heat = max(heat * (0.35 + 1.35 * tongue) - 0.05, 0.0);

    vec3 color = fireColor(heat);

    // A few bright embers rise through the hot air.
    vec2 ep = vec2(p.x * 16.0, p.y * 8.0 - iTime * (0.8 + 1.6 * mando3));
    vec2 cell = floor(ep);
    vec2 f = fract(ep) - 0.5;
    float rnd = hash(cell);
    vec2 off = vec2(hash(cell + 3.7), hash(cell + 9.1)) - 0.5;
    float ember = smoothstep(0.14, 0.0, length(f - off * 0.7)) * step(0.90, rnd);
    ember *= 0.55 + 0.45 * sin(iTime * 17.0 + rnd * 6.28);
    color += vec3(1.0, 0.75, 0.35) * ember * mando3 * 2.2 * smoothstep(0.08, 0.5, heat);

    // Warm glow on the wall near the edges.
    float glow = smoothstep(0.14, 0.0, d) * step(0.0, d);
    float flick = noise(vec2(p.x * 5.0, p.y * 5.0 - iTime * 1.7));
    color += vec3(1.0, 0.42, 0.12) * glow * mando4 * (0.25 + 0.75 * flick) * (0.6 + 0.6 * iBand1);

    color *= smoothstep(-0.004, 0.0, d);
    fragColor = vec4(hueShift(color) * (0.35 + level), 1.0);
}
