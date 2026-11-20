// Terreno Joy Division / Unknown Pleasures
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Densidad de lineas
// Mando: 2 = Amplitud de picos
// Mando: 3 = Anchura de linea
// Mando: 4 = Sensibilidad al level (audio fake)
// Descripcion: Terreno de lineas tipo Joy Division con picos segun ruido y level.
float hash21(vec2 p) {
    p = fract(p * vec2(0.3183099, 0.3678794));
    p += dot(p, p + 19.19);
    return fract(p.x * p.y);
}

float noise1(float x) {
    float i = floor(x);
    float f = fract(x);
    float a = hash21(vec2(i, 0.0));
    float b = hash21(vec2(i + 1.0, 0.0));
    return mix(a, b, smoothstep(0.0, 1.0, f));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float lines = mix(8.0, 20.0, mando1);
    float amp = mix(0.15, 0.5, mando2);
    float lw = mix(0.003, 0.012, mando3);
    float lvl = mix(0.2, 1.0, mando4) * level;

    vec3 col = vec3(0.02, 0.02, 0.03);

    float acc = 0.0;
    for (int i = 0; i < 20; i++) {
        float fi = float(i);
        float yBase = -0.8 + fi * (1.6 / lines);
        if (fi >= lines) break;
        // la linea solo puede estar a menos de amp + 0.15 de su base: fuera, no cuesta nada
        if (abs(p.y - yBase) > amp + 0.2) continue;
        // Picos: ruido + audio
        float n = noise1(p.x * 3.0 + fi * 1.7 + t * 0.4);
        float n2 = noise1(p.x * 7.0 - fi * 2.3 + t * 0.7);
        float peak = (n * 0.6 + n2 * 0.4) * amp;
        peak += lvl * 0.15 * sin(p.x * 5.0 + fi);
        float y = yBase + peak;
        float d = abs(p.y - y);
        acc += smoothstep(lw, 0.0, d);
    }

    col += vec3(0.9, 0.95, 1.0) * acc * 0.8;
    fragColor = vec4(col, 1.0);
}
