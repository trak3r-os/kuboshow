// Mando: 1 = Escala del campo
// Mando: 2 = Longitud del trazo
// Mando: 3 = Turbulencia
// Mando: 4 = Contraste
// Autor: Equipo de KuboShow Live
// Licencia: MIT
// Descripcion: Lineas de flujo estilo seda: ruido integrado a lo largo de un campo vectorial animado.

float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

vec2 flow(vec2 p, float t, float sc, float turb) {
    float th = 2.2 * sin(p.x * sc + t * 0.4 + 1.3 * sin(p.y * sc * 0.7 - t * 0.3))
             + 2.0 * cos(p.y * sc * 1.1 - t * 0.35)
             + turb * 2.5 * sin((p.x + p.y) * sc * 2.3 + t * 0.7);
    return vec2(cos(th), sin(th));
}

void mainImage(out vec4 color, in vec2 pix) {
    float t = iTime * speed;
    vec2 p = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float sc = 1.5 + mando1 * 4.0;
    float turb = mando3;
    float stp = 0.006 * (0.5 + mando2 * 2.0);
    float acc = 0.0, wsum = 0.0;
    vec2 f0 = flow(p, t, sc, turb);
    for (int dir = 0; dir < 2; dir++) {
        vec2 q = p;
        float sgn = dir == 0 ? 1.0 : -1.0;
        for (int i = 0; i < 7; i++) {
            q += sgn * stp * flow(q, t, sc, turb);
            float w = 1.0 - float(i) / 7.0;
            acc += w * h21(floor(q * 170.0));
            wsum += w;
        }
    }
    float v = acc / wsum;
    float lines = smoothstep(0.35, 0.8, v);
    float ang = atan(f0.y, f0.x) / 6.2831853;
    vec3 a = 0.5 + 0.5 * cos(6.2831 * (hue + ang * 0.6 + vec3(0.0, 0.33, 0.67)));
    float k = 0.6 + mando4 * 1.6;
    vec3 col = vec3(0.02, 0.015, 0.035) + a * pow(lines, 1.4) * k * (1.0 + 0.7 * level);
    col += a * 0.08 * v;
    color = vec4(col, 1.0);
}
