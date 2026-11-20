// Paisaje synthwave
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Densidad de rejilla
// Mando: 2 = Velocidad de avance
// Mando: 3 = Anchura de linea neon
// Mando: 4 = Paleta (magenta/cyan)
// Descripcion: Rejilla de suelo en perspectiva con lineas neon, sol rayado y montanas wireframe.
float hash11(float p) {
    p = fract(p * 0.1031);
    p *= p + 33.33;
    p *= p + p;
    return fract(p);
}

float lineMask(float d, float w) {
    return smoothstep(w, 0.0, abs(d));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float dens = mix(0.35, 1.0, mando1);
    float spd = mix(0.4, 1.6, mando2);
    float lw = mix(0.004, 0.02, mando3);
    float pal = mando4;

    vec3 col = vec3(0.02, 0.01, 0.06);

    // Cielo gradiente
    float sky = smoothstep(-0.1, 1.0, uv.y);
    col += mix(vec3(0.05, 0.02, 0.12), vec3(0.25, 0.05, 0.35), sky);

    // Sol rayado
    vec2 sunPos = vec2(0.0, 0.15);
    float sunR = 0.32;
    float dSun = length(p - sunPos);
    if (dSun < sunR) {
        float stripes = step(0.5, fract((p.y - sunPos.y) * 18.0 + t * 0.3));
        vec3 sunCol = mix(vec3(1.0, 0.55, 0.15), vec3(1.0, 0.85, 0.4), stripes);
        col = mix(col, sunCol, smoothstep(sunR, sunR - 0.02, dSun));
    }

    // Montanas wireframe
    float mY = -0.05;
    float ridge = 0.18 + 0.12 * sin(p.x * 3.0 + t * 0.2) + 0.06 * sin(p.x * 7.0 - t * 0.4);
    float mLine = lineMask(p.y - (mY + ridge), lw * 1.5);
    col += vec3(0.6, 0.2, 0.9) * mLine * smoothstep(0.4, -0.2, p.y);

    // Suelo en perspectiva
    float horizon = -0.05;
    if (p.y < horizon) {
        float depth = (horizon - p.y);
        float z = 1.0 / max(depth, 0.02);
        float xWorld = p.x * z;
        float zWorld = z * spd + t * spd;

        // Lineas longitudinales
        float gx = abs(fract(xWorld * dens) - 0.5);
        float lx = lineMask(gx, lw * z * 0.5);

        // Lineas transversales (avanzan)
        float gz = abs(fract(zWorld * dens) - 0.5);
        float lz = lineMask(gz, lw * z * 0.5);

        float grid = max(lx, lz);
        vec3 neon = mix(vec3(1.0, 0.2, 0.8), vec3(0.2, 0.9, 1.0), pal);
        col += neon * grid * smoothstep(horizon, horizon - 0.6, p.y);
    }

    fragColor = vec4(col, 1.0);
}
