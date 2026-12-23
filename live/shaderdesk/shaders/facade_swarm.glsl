// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Swarm
// Mando: 1 = Wind
// Mando: 2 = Swirl
// Mando: 3 = Ink
// Mando: 4 = Trail length
// Glowing ink rides a wind that crosses the wall and streams around the zones like water around stones; the
// streaks are sharpened into silk threads on black.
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

// Ink palette: azure, violet and coral, cycling smoothly.
vec3 tint(float v) {
    float a = fract(v);
    vec3 c = mix(vec3(0.10, 0.60, 1.00), vec3(0.70, 0.30, 1.00), smoothstep(0.0, 0.35, a));
    c = mix(c, vec3(1.00, 0.40, 0.50), smoothstep(0.35, 0.70, a));
    return mix(c, vec3(0.10, 0.60, 1.00), smoothstep(0.70, 1.0, a));
}

// The main wind direction, turning slowly forever.
vec2 mainDir(float t) {
    float ang = t * 0.05 + 0.9 * sin(t * 0.11);
    return vec2(cos(ang), sin(ang));
}

// Wind: main direction plus the curl of a smooth noise, so the swirl never pulls ink into a point.
vec2 windAt(vec2 p, float t) {
    vec2 q = p * 2.2 + vec2(t * 0.07, -t * 0.05);
    float e = 0.06;
    float s0 = noise(q);
    float sx = noise(q + vec2(e, 0.0));
    float sy = noise(q + vec2(0.0, e));
    vec2 curl = vec2(sy - s0, s0 - sx) / e;
    return mainDir(t) * (0.08 + 0.22 * mando1) + curl * (0.015 + 0.075 * mando2);
}

//! pasada A
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = contours
// rgb = ink. Each pixel asks the buffer where its ink came from; near a contour the wind loses its inward part
// and gains tangential speed, so the streams hug the edges and leave a wake behind every zone.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = contourDistance(uv);
    vec2 n = contourNormal(uv);
    float t = iTime;

    vec2 w = windAt(p, t) * (1.0 + 0.6 * iBand1);
    float near = smoothstep(0.12, 0.0, d) * step(0.0, d);
    vec2 tg = vec2(-n.y, n.x);
    w -= n * min(dot(w, n), 0.0) * near;                 // no flow into the zone
    w += tg * dot(w, tg) * near * (0.6 + 1.4 * mando2);  // faster along the edge

    // Advect the ink and let it fade; the injection below is scaled by (1 - decay) so trails never saturate.
    vec2 from = uv - w * vec2(1.0 / aspect, 1.0) * min(iTimeDelta, 0.05);
    float decay = mix(0.90, 0.99, mando4);
    vec3 ink = texture(iChannel0, from).rgb * decay;

    // New ink: sparse moving dots on the upwind side and along the contours.
    vec2 mdir = mainDir(t);
    float dens = 0.05 + 0.20 * mando3 + 0.30 * iOnset1;
    float boost = (1.0 + 1.8 * mando3) * (1.0 - decay) * (1.0 + 0.8 * iBand1 + iOnset1);
    vec2 mg = vec2(dot(p, mdir), dot(p, vec2(-mdir.y, mdir.x))) * 40.0;   // dot grid that turns with the wind
    float rndU = hash(floor(mg));
    float dotU = step(1.0 - dens, rndU) * smoothstep(0.45, 0.15, length(fract(mg) - 0.5));
    float up = dot(p - vec2(aspect, 1.0) * 0.5, mdir);
    dotU *= 1.0 - smoothstep(-0.30, 0.05, up);       // only on the upwind side
    ink += tint(rndU) * dotU * boost;
    vec3 edge = contourEdge(uv);
    float s = edge.x * edge.z * 30.0 + 2.5 * sin(t * 0.25 + edge.y * 6.0);   // dashes crawl along the edge
    float rndC = hash(vec2(floor(s), floor(edge.y * 13.0 + d * 90.0)));
    float dotC = step(1.0 - dens, rndC) * smoothstep(0.03, 0.0, d) * step(0.0, d);
    ink += tint(rndC + 0.37) * dotC * boost;

    fragColor = vec4(min(ink, 1.5) * step(0.0, d), 1.0);
}

//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
//! iChannel1 = contours
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 px = 1.0 / iResolution.xy;
    vec3 c0 = texture(iChannel0, uv).rgb;
    vec3 cR = texture(iChannel0, uv + vec2(px.x * 1.5, 0.0)).rgb;
    vec3 cL = texture(iChannel0, uv - vec2(px.x * 1.5, 0.0)).rgb;
    vec3 cU = texture(iChannel0, uv + vec2(0.0, px.y * 1.5)).rgb;
    vec3 cD = texture(iChannel0, uv - vec2(0.0, px.y * 1.5)).rgb;
    // The gradient of the ink sharpens the streaks into silk threads on black.
    float gx = dot(cR - cL, vec3(0.33));
    float gy = dot(cU - cD, vec3(0.33));
    float g = sqrt(gx * gx + gy * gy);
    float lum = dot(c0, vec3(0.33));
    float core = min(lum, 1.0);
    vec3 col = c0 * (0.45 + 2.6 * g) + c0 * c0 * 0.7 + vec3(core * core * core * 0.30);
    col += tint(lum) * g * 0.35;
    col *= 2.0 + iBand1 + 0.3 * iOnset1;
    col *= smoothstep(-0.003, 0.001, contourDistance(uv));   // the zones stay black
    fragColor = vec4(hueShift(col) * (0.35 + level), 1.0);
}
