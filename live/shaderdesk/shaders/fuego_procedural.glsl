// Mando: 1 = Altura
// Mando: 2 = Turbulencia
// Mando: 3 = Viento
// Mando: 4 = Intensidad
// Autor: Equipo de KuboShow Live
// Licencia: MIT
// Descripcion: Llamas procedurales con ruido fractal ascendente y paleta de brasa.

//! iChannel0 = texture:noise_grid filter=linear edge=repeat
// Value noise: the four corners and their blend are one read of a table of random numbers (noise_grid.png).
float vn(vec2 p) {
    vec2 i = floor(p), f = p - i;
    return texture(iChannel0, (i + 0.5 + f * f * (3.0 - 2.0 * f)) / 256.0).r;
}
float fbm(vec2 p, float turb) {
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; i++) { s += a * vn(p); p = p * (1.9 + 0.3 * turb) + 7.1; a *= 0.5; }
    return s;
}
void mainImage(out vec4 color, in vec2 pix) {
    float t = iTime * speed;
    vec2 uv = pix / iResolution.xy;
    float x = (uv.x - 0.5) * (iResolution.x / iResolution.y);
    float y = uv.y;
    float height = 0.45 + mando1 * 0.5 + level * 0.25;
    float turb = mando2;
    float wind = (mando3 - 0.5) * 1.2;
    vec2 q = vec2(x * 3.0 + wind * y * 2.0, y * 2.2 - t * 1.6);
    float n = fbm(q, turb);
    n += (fbm(q * 1.7 + vec2(0.0, -t * 0.9) + n, turb) - 0.5) * (0.4 + turb);
    float core = exp(-x * x * (6.0 - 3.0 * height));
    float heat = n * 1.35 * core + 0.25 * core - y / height;
    heat = clamp(heat * (0.8 + mando4 * 0.9), 0.0, 1.0);
    vec3 c = vec3(0.0);
    c = mix(c, vec3(0.55, 0.04, 0.01), smoothstep(0.0, 0.3, heat));
    c = mix(c, vec3(1.0, 0.35, 0.03), smoothstep(0.25, 0.6, heat));
    c = mix(c, vec3(1.0, 0.85, 0.35), smoothstep(0.55, 0.9, heat));
    c = mix(c, vec3(1.0, 0.97, 0.85), smoothstep(0.9, 1.0, heat));
    float g = hue - 0.5;
    c = mix(c, c.bgr, clamp(abs(g) * 1.6, 0.0, 0.8) * step(0.0, g));
    c += vec3(0.25, 0.05, 0.0) * exp(-y * 3.0) * core * 0.3;
    color = vec4(c, 1.0);
}
