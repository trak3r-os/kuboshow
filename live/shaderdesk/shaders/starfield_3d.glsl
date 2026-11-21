// Hyperdrive Starfield
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = speed (0.5-3.0)
// Mando: 2 = streak length (0.1-0.5)
// Mando: 3 = star density (0.2-1.0)
// Mando: 4 = color shift (0.0-1.0)
// Descripcion: Ultra-bright 3D starfield with extreme perspective warp, hyper-streaks, and rapid color cycling

const float PI = 3.14159265359;
const int MAX_STARS = 512;

vec3 hash33(vec3 p) {
    p = fract(p * vec3(443.897, 441.423, 437.195));
    p += dot(p, p.yxz + 19.19);
    return fract(vec3(p.x * p.y, p.x * p.z, p.y * p.z));
}

float starShape(vec2 uv, float size) {
    uv = abs(uv);
    float d = max(uv.x, uv.y);
    float m = min(uv.x, uv.y);
    return smoothstep(size, 0.0, d) * smoothstep(0.0, size * 0.7, m);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    vec2 center = uv;

    // Enhanced time and knobs
    float time = iTime * mix(1.0, 5.0, mando1);
    float streakLen = mix(0.1, 0.5, mando2);
    float density = mix(0.2, 1.0, mando3);
    float colorShift = mix(0.0, 1.0, mando4);

    // Extreme warp effect
    float warp = sin(time * 1.5) * 0.5;
    uv.x += sin(uv.y * 20.0 + time * 2.0) * warp;
    uv.y += cos(uv.x * 20.0 + time * 1.5) * warp;

    // Hyper-bright starfield
    vec3 col = vec3(0.0);
    float total = 0.0;

    for (int i = 0; i < MAX_STARS; i++) {
        vec3 p = hash33(vec3(float(i), float(i * i), float(i * i * i)));
        float z = fract(p.z + time * 0.3);
        float size = mix(0.05, 0.15, p.x) * (1.0 - z * 0.8);

        vec2 pos = p.xy * 2.0 - 1.0;
        pos += center * z * 0.8;
        pos.x += sin(time * 1.0 + p.y * 30.0) * 0.3 * z;
        pos.y += cos(time * 1.2 + p.x * 30.0) * 0.3 * z;

        // Hyper-streaks
        vec2 dir = normalize(pos - center);
        vec2 streakPos = pos - dir * streakLen * (1.0 - z);

        // Ultra-bright stars with sharp edges
        float s = starShape(uv - pos, size);
        float streak = starShape(uv - streakPos, size * 0.8);

        // Rapid color cycling with high contrast
        vec3 starCol = mix(
            vec3(1.0, 0.3, 0.1),
            vec3(0.1, 0.5, 1.0),
            sin(time * 2.0 + p.x * 10.0) * 0.5 + 0.5
        );
        starCol = mix(starCol, vec3(0.8, 0.2, 0.9), colorShift);

        // Add glow effect with sharp falloff
        float glow = smoothstep(0.0, 0.1, size - length(uv - pos));
        starCol += glow * vec3(0.8, 1.0, 1.2);

        // Apply star and streak contributions
        col += s * starCol * (1.0 - z * 0.6) * 2.0;
        col += streak * starCol * 0.7 * (1.0 - z * 0.8) * 2.0;
        total += s + streak * 0.7;
    }

    // Final color with maximum contrast
    col = mix(vec3(0.1), col, smoothstep(0.0, 1.0, total * 3.0));
    col = pow(col, vec3(1.8)); // Extreme contrast boost
    col = clamp(col, 0.0, 1.0);

    // Add subtle background glow
    vec3 bg = vec3(0.05) * (0.5 + 0.5 * sin(time * 0.5));
    col = mix(bg, col, smoothstep(0.0, 1.0, length(uv) * 0.8));

    // Ensure full screen coverage
    col += 0.1 * (1.0 - length(uv)) * vec3(0.8, 0.9, 1.0);

    fragColor = vec4(col, 1.0);
}
