// Plasma clasico demoscene
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Frecuencia del plasma
// Mando: 2 = Velocidad de animacion
// Mando: 3 = Contraste
// Mando: 4 = Paleta (hue)
// Descripcion: Plasma clasico con suma de senos y paleta controlada por hue.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float freq = mix(2.0, 8.0, mando1);
    float spd = mix(0.3, 1.5, mando2);
    float contrast = mix(0.5, 1.5, mando3);
    float hueCol = mando4;

    float v = sin(p.x * freq + t * spd)
            + sin(p.y * freq * 1.3 - t * spd * 0.8)
            + sin((p.x + p.y) * freq * 0.7 + t * spd * 1.2)
            + sin(length(p) * freq * 1.5 - t * spd);

    v = v * 0.25;
    v = v * contrast;

    // Paleta
    float h = hueCol + v * 0.3;
    vec3 c = vec3(
        0.5 + 0.5 * sin(h * 6.2831853),
        0.5 + 0.5 * sin(h * 6.2831853 + 2.094),
        0.5 + 0.5 * sin(h * 6.2831853 + 4.188)
    );

    fragColor = vec4(c, 1.0);
}
