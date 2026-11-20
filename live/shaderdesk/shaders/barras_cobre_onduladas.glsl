// Barras de cobre onduladas
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Amplitud de onda
// Mando: 2 = Velocidad de onda
// Mando: 3 = Anchura de barra
// Mando: 4 = Paleta cobre/oro
// Descripcion: Barras horizontales onduladas estilo copper bars demoscene.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float amp = mix(0.05, 0.25, mando1);
    float spd = mix(0.5, 2.0, mando2);
    float barW = mix(0.03, 0.08, mando3);
    float pal = mando4;

    vec3 col = vec3(0.02, 0.02, 0.04);

    float acc = 0.0;
    for (int i = 0; i < 12; i++) {
        float fi = float(i);
        float yBase = -0.9 + fi * 0.16;
        float wave = sin(p.x * 3.0 + t * spd + fi * 1.3) * amp
                   + sin(p.x * 6.0 - t * spd * 0.7 + fi) * amp * 0.5;
        float y = yBase + wave;
        float d = abs(p.y - y);
        acc += smoothstep(barW, 0.0, d);
    }

    vec3 copper = mix(vec3(0.9, 0.5, 0.2), vec3(1.0, 0.8, 0.4), pal);
    col += copper * acc * 0.9;

    // Brillo
    col += vec3(1.0, 0.9, 0.7) * acc * acc * 0.2;

    fragColor = vec4(col, 1.0);
}
