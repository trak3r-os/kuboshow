// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Hologram
// Mando: 1 = Scan lines
// Mando: 2 = Flicker
// Mando: 3 = Light cone
// Mando: 4 = Solidity
// The person appears as a blue hologram: scan lines, rows that jump, a bright rim and a slight
// see-through, standing in a cone of light that rises from a projector on the ground.
//! iChannel0 = camera
//! iChannel1 = camera:flow

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 hueShift(vec3 color) {
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;
    float cut = step(0.5, iCamera.y);
    float x = (uv.x - 0.5) * aspect;

    // Rows that jump sideways now and then.
    float row = floor(uv.y * 34.0), tick = floor(mod(iTime, 100.0) * 7.0);
    float jump = step(1.0 - 0.11 * mando2 - 0.08 * iOnset1, hash(vec2(row, tick)));
    float shift = jump * (hash(vec2(row, tick + 7.0)) - 0.5) * (0.02 + 0.08 * mando2)
                + sin(uv.y * 26.0 - iTime * 4.0) * 0.004 * mando2;
    vec2 q = uv + vec2(shift, 0.0);

    vec4 c = camera(q);
    vec2 e = vec2(0.008 / aspect, 0.008);
    vec4 cl = camera(q - vec2(e.x, 0.0)), cr = camera(q + vec2(e.x, 0.0)), cu = camera(q + vec2(0.0, e.y));
    float soft = cameraSoft(q);
    float lum = luma(c.rgb);

    // With a cut-out the rim is the silhouette; without one, the edges inside the picture.
    float rim = max(c.a - min(min(cl.a, cr.a), cu.a), 0.0) * cut;
    float edges = abs(luma(cr.rgb) - luma(cl.rgb)) + abs(luma(cu.rgb) - lum);

    float body, lines;
    if (cut > 0.5) {
        body = c.a * (0.20 + 1.05 * lum * lum + 0.25 * lum);
        lines = c.a * min(edges * 1.6, 0.6);
    } else {
        // The whole picture inside the volume of the projector.
        float volume = smoothstep(0.0, -0.12, abs(x) - (0.30 + uv.y * 0.32)) * smoothstep(1.0, 0.86, uv.y);
        body = volume * c.a * (0.65 * lum * lum + 0.45 * soft);
        lines = volume * c.a * min(edges * 2.6, 0.9);
    }

    float line = smoothstep(-0.35, 0.55, sin(fragCoord.y / iResolution.y * 560.0 - iTime * 9.0));
    float scan = mix(1.0, 0.22 + 0.95 * line, clamp(0.15 + 1.4 * mando1, 0.0, 1.0));
    float away = (fract(uv.y * 0.8 - iTime * 0.22) - 0.5) * 11.0;
    float roll = exp(-away * away);                         // a bright band that climbs
    float flick = 1.0 - (0.06 + 0.2 * mando2) * step(0.6, hash(vec2(tick, 3.0)));

    float v = body * (0.55 + 0.75 * mando4) + lines * 0.8;
    vec3 holo = mix(vec3(0.0, 0.10, 0.55), vec3(0.05, 0.65, 1.0), smoothstep(0.05, 0.60, v));
    holo = mix(holo, vec3(0.80, 1.0, 1.0), smoothstep(0.65, 1.25, v));
    holo *= clamp(v * 1.7, 0.0, 1.15);
    holo += vec3(0.35, 0.85, 1.0) * rim * (1.0 + 0.8 * iBand2);
    holo += vec3(0.1, 0.55, 0.9) * roll * (cut > 0.5 ? c.a * 0.55 : min(v, 1.0) * 0.5);
    holo *= scan * flick;

    // The cone of light and the projector it comes from: under the camera's picture, wherever it is put.
    float zoom = clamp(cam_zoom > 0.0 ? cam_zoom : 1.0, 0.3, 1.6);
    vec2 foot = vec2(0.5 * cam_x * aspect, max(0.5 + 0.5 * cam_y - 0.5 * zoom, 0.0));
    x = (x - foot.x) / zoom;
    float up = (uv.y - foot.y) / zoom;
    float half_ = 0.11 + up * 0.46;
    float cone = smoothstep(half_, half_ * 0.45, abs(x)) * pow(clamp(1.0 - up * 0.85, 0.0, 1.0), 1.6) * step(0.0, up);
    float angle = x / (max(up, 0.0) + 0.22);
    float rays = 0.65 + 0.22 * sin(angle * 31.0 + iTime * 1.3) + 0.13 * sin(angle * 67.0 - iTime * 2.1);
    float rise = 0.85 + 0.15 * sin(up * 40.0 - iTime * 5.0);
    float d = length(vec2(x / 0.30, (up - 0.028) / 0.028));
    float disc = exp(-(d - 1.0) * (d - 1.0) * 25.0) + 0.55 * smoothstep(1.0, 0.0, d);
    float idle = 0.35 + 0.65 * iCamera.x;
    vec3 light = vec3(0.03, 0.30, 0.75) * cone * rays * rise * mando3 * 0.75
               + vec3(0.15, 0.65, 1.0) * disc * (0.25 + 1.1 * mando3);
    light *= idle * (1.0 + 0.7 * iBand1) * flick;

    // Where the person is solid the cone hardly shows through.
    float cover = cut > 0.5 ? c.a * mando4 * 0.8 : 0.0;
    vec3 color = light * (1.0 - cover) + holo;
    // Faint halo around the figure.
    color += vec3(0.02, 0.18, 0.45) * soft * (1.0 - c.a) * cut * 0.6;

    fragColor = vec4(hueShift(color), 1.0);
}
