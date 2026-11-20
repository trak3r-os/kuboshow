// Esfera de latitud-longitud de alambre
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Velocidad de rotacion
// Mando: 2 = Anchura de linea
// Mando: 3 = Densidad de meridianos
// Mando: 4 = Color
// Descripcion: Esfera wireframe con meridianos y paralelos rotando, proyeccion ortografica.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float rotSpd = mix(0.3, 1.5, mando1);
    float lw = mix(0.004, 0.016, mando2);
    float merid = mix(6.0, 16.0, mando3);
    float hueCol = mando4;

    vec3 col = vec3(0.02, 0.02, 0.05);

    float r = length(p);
    float ang = atan(p.y, p.x);

    // Meridianos: lineas radiales (rotan)
    float aRot = ang + t * rotSpd;
    float mPhase = fract(aRot * merid / 6.2831853);
    float mDist = min(mPhase, 1.0 - mPhase) * 6.2831853 / merid;
    float merLine = smoothstep(lw, 0.0, mDist) * smoothstep(1.0, 0.85, r);

    // Paralelos: circulos horizontales
    float acc = 0.0;
    for (int i = 0; i < 10; i++) {
        float lat = -1.0 + float(i) * 0.22;
        float yLine = lat;
        float d = abs(p.y - yLine);
        acc += smoothstep(lw, 0.0, d) * smoothstep(1.0, 0.85, r);
    }

    vec3 c = mix(vec3(0.3, 0.9, 1.0), vec3(1.0, 0.5, 0.8), hueCol);
    col += c * (merLine + acc) * 0.9;

    // Halo exterior
    col += c * smoothstep(1.05, 0.95, r) * smoothstep(0.95, 1.0, r) * 0.4;

    fragColor = vec4(col, 1.0);
}
