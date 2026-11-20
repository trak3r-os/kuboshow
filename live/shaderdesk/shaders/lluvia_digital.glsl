// Mando: 1 = Densidad de columnas
// Mando: 2 = Longitud de estela
// Mando: 3 = Velocidad de caida
// Mando: 4 = Brillo de la cabeza
// Autor: Equipo de KuboShow Live
// Licencia: MIT
// Descripcion: Lluvia digital de glifos con estela, cabeza brillante y color enlazado al tono.

float h11(float n) { return fract(sin(n * 127.1) * 43758.5453); }
float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

float glyph(vec2 f, float seed) {
    vec2 g = floor(f * vec2(3.0, 5.0));
    vec2 q = fract(f * vec2(3.0, 5.0));
    float on = step(0.35, h21(g + seed * 17.0));
    float box = step(0.05, q.x) * step(q.x, 0.95) * step(0.05, q.y) * step(q.y, 0.95);
    float frame = step(0.1, f.x) * step(f.x, 0.9) * step(0.08, f.y) * step(f.y, 0.92);
    return on * box * frame;
}

void mainImage(out vec4 color, in vec2 pix) {
    float t = iTime * speed;
    float rows = 14.0 + floor(mando1 * 26.0);
    vec2 cell = pix / (iResolution.y / rows);
    float c = floor(cell.x);
    float r = floor(cell.y);
    float trail = 5.0 + mando2 * 22.0;
    float s = 0.5 + 1.5 * h11(c + 3.0);
    float sp = (0.25 + mando3 * 1.5) * s * 4.0;
    float period = rows + trail + 6.0 * h11(c + 11.0);
    float phase = mod(r + t * sp + 40.0 * h11(c), period);
    float body = phase < trail ? pow(1.0 - phase / trail, 1.6) : 0.0;
    float head = phase < 1.0 ? 1.0 : 0.0;
    float g = glyph(fract(cell), floor(t * 3.0 * s) + c * 7.0 + r);
    float I = (body * 1.6 + head * (1.0 + mando4 * 1.5)) * g;
    I = I * (1.0 + 0.8 * level) + body * 0.18;
    vec3 a = 0.5 + 0.5 * cos(6.2831 * (hue + vec3(0.33, 0.0, 0.67)));
    vec3 col = vec3(0.0, 0.01, 0.015) + a * I * 0.9 + vec3(1.0) * head * g * (0.3 + mando4 * 0.6);
    col += a * 0.10 * body * step(0.5, fract(cell.x)) * 0.0 + a * 0.05 * body;
    color = vec4(col, 1.0);
}
