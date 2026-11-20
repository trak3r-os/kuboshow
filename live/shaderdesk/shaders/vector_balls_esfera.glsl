// Vector balls / puntos de esfera girando
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Velocidad de giro
// Mando: 2 = Numero de puntos (16..32)
// Mando: 3 = Tamano de punto
// Mando: 4 = Color
// Descripcion: Puntos de una esfera girando con profundidad, estilo vector balls.
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float spd = mix(0.3, 1.5, mando1);
    float count = mix(16.0, 32.0, mando2);
    float size = mix(0.02, 0.06, mando3);
    float hueCol = mando4;

    vec3 col = vec3(0.02, 0.02, 0.05);

    float a = t * spd;
    float ca = cos(a), sa = sin(a);

    for (int i = 0; i < 32; i++) {
        if (float(i) >= count) break;
        float fi = float(i);
        // Distribucion esferica
        float phi = fi * 2.3999632;
        float zz = 1.0 - 2.0 * (fi + 0.5) / count;
        float rr = sqrt(max(1.0 - zz * zz, 0.0));
        vec3 v = vec3(rr * cos(phi), rr * sin(phi), zz);
        // Rotar
        v = vec3(v.x * ca - v.z * sa, v.y, v.x * sa + v.z * ca);
        float persp = 1.0 / (2.0 - v.z);
        vec2 sp = vec2(v.x * persp, v.y * persp);
        vec2 dd = p - sp;
        if (dot(dd, dd) > size * size) continue;   // lejos del punto: no suma nada
        float d = length(dd);
        float depth = smoothstep(0.0, 1.0, (v.z + 1.0) * 0.5);
        float ball = smoothstep(size, 0.0, d);
        col += mix(vec3(1.0, 1.0, 1.0), vec3(0.5, 0.8, 1.0), hueCol) * ball * (0.4 + depth * 0.6);
    }

    fragColor = vec4(col, 1.0);
}
