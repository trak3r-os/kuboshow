// Tunel de anillos poligonales wireframe
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Numero de anillos (densidad)
// Mando: 2 = Velocidad de avance
// Mando: 3 = Anchura de linea
// Mando: 4 = Paleta
// Descripcion: Tunel de anillos poligonales wireframe avanzando hacia el centro.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float rings = mix(6.0, 18.0, mando1);
    float spd = mix(0.5, 2.0, mando2);
    float lw = mix(0.004, 0.018, mando3);
    float pal = mando4;

    vec3 col = vec3(0.02, 0.02, 0.05);

    float r = length(p);
    float ang = atan(p.y, p.x);

    // Anillos: cada uno es un poligono de N lados
    float z = t * spd;
    float ringPhase = fract(z * rings * 0.15);
    float radius = mix(0.15, 1.2, ringPhase);

    // Poligono: distancia angular a vertices
    float sides = 8.0;
    float segAng = 6.2831853 / sides;
    float aMod = mod(ang + t * 0.3, segAng);
    float distToEdge = min(aMod, segAng - aMod);

    // Linea del anillo
    float ringLine = smoothstep(lw, 0.0, abs(r - radius)) * smoothstep(segAng * 0.5, 0.0, distToEdge);

    // Multiples anillos con offset
    float acc = 0.0;
    for (int i = 0; i < 8; i++) {
        float rr = fract(ringPhase + float(i) * 0.125);
        float rad = mix(0.15, 1.2, rr);
        float line = smoothstep(lw, 0.0, abs(r - rad)) * smoothstep(segAng * 0.5, 0.0, distToEdge);
        acc += line;
    }

    vec3 c1 = mix(vec3(0.2, 0.8, 1.0), vec3(1.0, 0.3, 0.7), pal);
    col += c1 * acc * (1.0 - r * 0.5);

    // Centro brillante
    col += vec3(1.0, 0.9, 0.6) * smoothstep(0.08, 0.0, r) * 0.6;

    fragColor = vec4(col, 1.0);
}
