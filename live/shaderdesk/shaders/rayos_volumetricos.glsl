// Mando: 1 = Tamano de los obstaculos
// Mando: 2 = Longitud de los rayos
// Mando: 3 = Movimiento de la luz
// Mando: 4 = Intensidad
// Autor: Equipo de KuboShow Live
// Licencia: MIT
// Descripcion: Rayos volumetricos (god rays) desde una luz orbitante tras columnas giratorias, con haces nitidos.

// Obstaculos: ruedas de columnas que giran alrededor del centro
float occ(vec2 p, float t, float size) {
    float r = length(p);
    float a = atan(p.y, p.x) + t * 0.12 + 0.6 * sin(r * 3.0 - t * 0.3);
    float n = 5.0 + floor(size * 5.0);
    float sect = abs(fract(a / 6.2831853 * n) - 0.5);
    float ring = abs(fract(r * 2.2 - t * 0.05) - 0.5);
    float m = smoothstep(0.20, 0.17, sect) * smoothstep(0.10, 0.18, ring + 0.12 * size);
    return m;
}

void mainImage(out vec4 color, in vec2 pix) {
    float t = iTime * speed;
    vec2 p = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float lt = t * (0.1 + mando3 * 0.7);
    vec2 L = vec2(0.30 * sin(lt), 0.20 * cos(lt * 1.3));
    float len = 0.7 + mando2 * 0.3;
    vec2 stepv = (L - p) * len / 14.0;
    vec2 q = p;
    float lightSum = 0.0, decay = 1.0;
    for (int i = 0; i < 14; i++) {
        lightSum += (1.0 - occ(q, t, mando1)) * decay;
        decay *= 0.88;
        q += stepv;
    }
    lightSum = lightSum / 6.0;
    float dl = length(p - L);
    float core = 0.01 / (dl * dl + 0.01);
    float self = occ(p, t, mando1);
    vec3 a = 0.5 + 0.5 * cos(6.2831 * (hue + vec3(0.0, 0.33, 0.67)));
    vec3 b = 0.5 + 0.5 * cos(6.2831 * (hue + 0.4 + vec3(0.0, 0.33, 0.67)));
    float k = (0.5 + mando4 * 1.5) * (1.0 + 0.6 * level);
    float shafts = pow(clamp(lightSum, 0.0, 1.5), 2.2);
    vec3 col = vec3(0.01, 0.008, 0.02);
    col += mix(a, b, clamp(dl * 1.4, 0.0, 1.0)) * shafts * k * 0.9;
    col *= 1.0 - self * 0.92;
    col += vec3(0.02, 0.015, 0.03) * self + a * self * 0.04;
    col += vec3(1.0, 0.95, 0.85) * core * 0.7;
    color = vec4(col, 1.0);
}
