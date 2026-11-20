// Mando: 1 = Velocidad warp
// Mando: 2 = Longitud de estela
// Mando: 3 = Densidad
// Mando: 4 = Tinte
// Autor: Equipo de KuboShow Live
// Licencia: MIT
// Descripcion: Viaje a velocidad warp: estrellas que salen del centro y se alargan en estrias radiales.

float h11(float n) { return fract(sin(n * 91.345) * 47453.5453); }

void mainImage(out vec4 color, in vec2 pix) {
    float t = iTime * speed;
    vec2 uv = (pix - 0.5 * iResolution.xy) / iResolution.y;
    float r = length(uv);
    float a = atan(uv.y, uv.x) / 6.2831853 + 0.5;
    float warp = 0.15 + mando1 * 1.2 + level * 0.5;
    float trail = 0.05 + mando2 * 0.5;
    float cells = 30.0 + mando3 * 90.0;
    vec3 tint = mix(vec3(0.55, 0.75, 1.0), vec3(1.0, 0.75, 0.45), mando4);
    tint = mix(tint, vec3(0.95, 0.45, 0.95), hue * 0.6);
    float acc = 0.0;
    for (int i = 0; i < 4; i++) {
        float L = float(i);
        float n = cells * (1.0 + L * 0.5);
        float x = a * n + L * 7.3;
        float id = floor(x) + L * 131.0;
        float f = fract(x) - 0.5;
        float h1 = h11(id), h2 = h11(id + 17.0), h3 = h11(id + 53.0);
        if (h1 < 0.45) continue;
        float p = fract(h2 + t * warp * (0.12 + 0.2 * h3));
        p = p * p * 1.4;
        float len = p * trail * (0.6 + h3);
        float side = abs(f) * r * 6.2831853 / n;
        float line = smoothstep(0.0025 + 0.004 * r, 0.0, side);
        float along = smoothstep(p - len, p, r) * step(r, p);
        float head = smoothstep(0.012 + 0.02 * p, 0.0, length(vec2(r - p, side)));
        acc += (line * along * 0.8 + head * 1.5) * (0.35 + 0.65 * smoothstep(0.0, 0.5, p)) * (1.0 - 0.15 * L);
    }
    vec3 col = vec3(0.01, 0.015, 0.04) + tint * acc * (0.8 + level);
    col += tint * 0.08 * exp(-r * 5.0) * (0.5 + level);
    color = vec4(col, 1.0);
}
