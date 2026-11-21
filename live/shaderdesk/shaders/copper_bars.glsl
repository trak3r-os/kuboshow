// Amiga Copper Bars
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = bar count (3..9)
// Mando: 2 = bounce speed (0.4..2.2)
// Mando: 3 = bar thickness (0.06..0.22)
// Mando: 4 = palette hue shift (0..1)
// Descripcion: Sine-bouncing Amiga copper bars with bright centre lines over a dark scanline raster, sorted by phase for correct depth.

const float PI = 3.14159265;

vec3 palette(float t, float shift) {
    // t in 0..1 around the bar; shift rotates hue
    float h = fract(t + shift);
    // cheap hue ramp: red -> orange -> yellow -> green -> cyan -> blue
    vec3 c;
    if (h < 0.16)      c = mix(vec3(1.0, 0.15, 0.05), vec3(1.0, 0.55, 0.10), h / 0.16);
    else if (h < 0.32) c = mix(vec3(1.0, 0.55, 0.10), vec3(1.0, 0.95, 0.25), (h - 0.16) / 0.16);
    else if (h < 0.48) c = mix(vec3(1.0, 0.95, 0.25), vec3(0.35, 1.0, 0.35), (h - 0.32) / 0.16);
    else if (h < 0.64) c = mix(vec3(0.35, 1.0, 0.35), vec3(0.20, 0.85, 1.0), (h - 0.48) / 0.16);
    else if (h < 0.80) c = mix(vec3(0.20, 0.85, 1.0), vec3(0.25, 0.35, 1.0), (h - 0.64) / 0.16);
    else               c = mix(vec3(0.25, 0.35, 1.0), vec3(1.0, 0.15, 0.05), (h - 0.80) / 0.20);
    return c;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float aspect = iResolution.x / iResolution.y;

    // Knobs
    float barCount   = mix(3.0, 9.0, mando1);
    float speed      = mix(0.4, 2.2, mando2);
    float thickness  = mix(0.06, 0.22, mando3);
    float hueShift   = mando4;

    // Dark raster background with scanlines
    float scan = 0.5 + 0.5 * sin(uv.y * iResolution.y * 1.6);
    vec3 bg = vec3(0.02, 0.03, 0.05) + vec3(0.03, 0.04, 0.06) * scan;
    // subtle vignette
    float v = smoothstep(1.2, 0.2, length(uv - 0.5));
    bg *= mix(0.6, 1.0, v);

    vec3 col = bg;

    // Bars: each bar has a phase; sort by phase for depth (draw far first)
    // We iterate over a fixed max of 12 slots, but only use barCount of them.
    const int MAXBARS = 12;
    float phases[MAXBARS];
    float ys[MAXBARS];
    int n = int(barCount);

    for (int i = 0; i < MAXBARS; i++) {
        float fi = float(i);
        // phase offset per bar
        float ph = fi * (PI / float(n));
        phases[i] = ph;
        // vertical bounce: sine with per-bar phase, amplitude in uv space
        float amp = 0.28 + 0.10 * sin(fi * 1.7);
        ys[i] = 0.5 + amp * sin(iTime * speed + ph);
    }

    // Draw bars from back (largest phase) to front (smallest phase)
    // Simple approach: iterate sorted by phase descending.
    for (int k = 0; k < MAXBARS; k++) {
        if (k >= n) break;
        // find bar with k-th largest phase
        int best = -1;
        float bestPh = -1.0;
        for (int i = 0; i < MAXBARS; i++) {
            if (i >= n) continue;
            // mark used by checking a small flag via phase comparison trick:
            // we simply pick the largest phase not yet drawn using a bitmask-free approach:
            // Since phases are distinct and we draw in order, we can just sort by index.
        }
        // Simpler: draw in order of decreasing phase by iterating i from n-1 down to 0
        // (phases increase with i, so i=n-1 is farthest).
        int idx = n - 1 - k;
        float ph = phases[idx];
        float yc = ys[idx];

        // Bar shape: horizontal band centered at yc with thickness
        float dy = abs(uv.y - yc);
        float band = smoothstep(thickness, thickness * 0.55, dy);
        if (band <= 0.0) continue;

        // Gradient across the bar (vertical ramp) using palette
        float t = clamp((uv.y - (yc - thickness)) / (2.0 * thickness), 0.0, 1.0);
        vec3 c = palette(t, hueShift);

        // Bright centre line
        float centre = smoothstep(0.012, 0.0, dy);
        c += vec3(1.0) * centre * 0.9;

        // Slight horizontal fade at edges for depth feel
        float edge = smoothstep(0.0, 0.08, uv.x) * smoothstep(1.0, 0.92, uv.x);
        c *= mix(0.7, 1.0, edge);

        // Depth: farther bars slightly darker
        float depth = float(k) / float(max(n - 1, 1));
        c *= mix(1.0, 0.55, depth);

        col = mix(col, c, band);
    }

    // Final scanline overlay on top for CRT feel
    float scan2 = 0.5 + 0.5 * sin(fragCoord.y * 1.4 + iTime * 0.5);
    col *= mix(0.85, 1.0, scan2);

    fragColor = vec4(col, 1.0);
}
