// Moire de circulos concentricos interferentes
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Frecuencia de circulos
// Mando: 2 = Velocidad de interferencia
// Mando: 3 = Anchura de linea
// Mando: 4 = Paleta
// Descripcion: Moire de circulos concentricos interferentes.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float freq = mix(8.0, 30.0, mando1);
    float spd = mix(0.3, 1.5, mando2);
    float lw = mix(0.02, 0.08, mando3);
    float pal = mando4;

    vec3 col = vec3(0.02, 0.02, 0.05);

    float r1 = length(p);
    float r2 = length(p - vec2(0.15 * sin(t * spd), 0.15 * cos(t * spd)));

    float c1 = sin(r1 * freq + t * spd);
    float c2 = sin(r2 * freq * 1.1 - t * spd * 0.8);

    float moire = c1 * c2;
    float band = smoothstep(lw, 0.0, abs(moire));

    vec3 c = mix(vec3(0.3, 0.8, 1.0), vec3(1.0, 0.4, 0.7), pal);
    col += c * band * 0.8;

    // Centro
    col += vec3(1.0) * smoothstep(0.1, 0.0, r1) * 0.5;

    fragColor = vec4(col, 1.0);
}
