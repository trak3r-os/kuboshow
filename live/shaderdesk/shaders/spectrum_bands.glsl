// Octave Spectrum
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = bar gain
// Mando: 2 = onset flash
// Mando: 3 = glow
// Mando: 4 = colour shift (hue)
// Descripcion: Eight glowing bars driven directly by the live octave bands (iBand1..8) with a flash on each band onset (iOnset1..8); idles with a gentle wave when there is no audio.
vec3 pal(float t) {
    return 0.5 + 0.5 * cos(6.2831 * (t + vec3(0.0, 0.33, 0.67)));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float gain = mix(0.6, 1.6, mando1);
    float flash = mix(0.0, 1.5, mando2);
    float glow = mix(0.5, 2.5, mando3);
    float hue = mando4;
    float bands[8];
    bands[0] = iBand1; bands[1] = iBand2; bands[2] = iBand3; bands[3] = iBand4;
    bands[4] = iBand5; bands[5] = iBand6; bands[6] = iBand7; bands[7] = iBand8;
    float ons[8];
    ons[0] = iOnset1; ons[1] = iOnset2; ons[2] = iOnset3; ons[3] = iOnset4;
    ons[4] = iOnset5; ons[5] = iOnset6; ons[6] = iOnset7; ons[7] = iOnset8;
    float total = 0.0;
    for (int i = 0; i < 8; i++) total += bands[i] + ons[i];
    float idle = step(total, 0.001);
    float x = uv.x * 8.0;
    int idx = int(clamp(floor(x), 0.0, 7.0));
    float cx = fract(x) - 0.5;
    float fi = float(idx);
    float b = bands[idx];
    float o = ons[idx];
    b = mix(b, 0.35 + 0.25 * sin(iTime * 1.7 + fi * 0.8), idle);
    float h = clamp(b * gain, 0.02, 0.95);
    float inBar = smoothstep(0.42, 0.36, abs(cx));
    float body = inBar * smoothstep(h + 0.01, h - 0.01, uv.y);
    float top = inBar * exp(-abs(uv.y - h) * 40.0);
    vec3 col = pal(hue + fi / 8.0 * 0.7);
    vec3 bg = mix(vec3(0.02, 0.02, 0.05), vec3(0.06, 0.03, 0.10), uv.y);
    vec3 outc = bg;
    outc += col * body * (0.55 + 0.45 * (1.0 - uv.y / max(h, 0.05)));
    outc += col * top * glow;
    outc += col * o * flash * smoothstep(0.5, 0.0, abs(cx)) * (1.0 - uv.y) * 0.8;
    outc += col * 0.06 * glow * exp(-abs(cx) * 6.0) * b;
    fragColor = vec4(clamp(outc, 0.0, 1.0), 1.0);
}
