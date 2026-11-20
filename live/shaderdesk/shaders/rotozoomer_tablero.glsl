// Rotozoomer con tablero procedimental
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Velocidad de rotacion
// Mando: 2 = Velocidad de zoom
// Mando: 3 = Tamano del tablero
// Mando: 4 = Paleta
// Descripcion: Rotozoomer clasico con patron de tablero procedimental.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float rotSpd = mix(0.3, 1.5, mando1);
    float zoomSpd = mix(0.5, 2.0, mando2);
    float tile = mix(4.0, 12.0, mando3);
    float pal = mando4;

    float a = t * rotSpd;
    float ca = cos(a), sa = sin(a);
    vec2 q = vec2(p.x * ca - p.y * sa, p.x * sa + p.y * ca);

    float zoom = 1.0 + 0.5 * sin(t * zoomSpd);
    q *= zoom;

    // Tablero
    float cx = floor(q.x * tile);
    float cy = floor(q.y * tile);
    float checker = mod(cx + cy, 2.0);

    vec3 c1 = mix(vec3(0.1, 0.2, 0.4), vec3(0.9, 0.3, 0.5), pal);
    vec3 c2 = mix(vec3(0.8, 0.9, 1.0), vec3(0.2, 0.6, 0.9), pal);
    vec3 col = mix(c1, c2, checker);

    // Lineas de borde del tablero
    float fx = abs(fract(q.x * tile) - 0.5);
    float fy = abs(fract(q.y * tile) - 0.5);
    float edge = smoothstep(0.48, 0.5, max(fx, fy));
    col += vec3(1.0) * edge * 0.3;

    fragColor = vec4(col, 1.0);
}
