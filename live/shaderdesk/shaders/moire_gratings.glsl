// Autor: KuboShow Live
// Licencia: MIT
// Mando: N = moire_gratings

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;

    float density = 8.0 + mando1 * 20.0;
    float rotAmp = 0.15 + mando2 * 0.9;
    float balance = 0.3 + mando3 * 0.7;
    float contrast = 0.15 + mando4 * 0.6;

    float t = mod(iTime, 8.0) * (6.2831853 / 8.0);
    float ang1 = atan(p.y, p.x) + rotAmp * sin(t);
    float ang2 = atan(p.y, p.x) - rotAmp * cos(t);

    float g1 = sin(ang1 * density + t * 2.0);
    float g2 = sin(ang2 * density - t * 2.0);

    float m = g1 * balance + g2 * (1.0 - balance);
    float aa = fwidth(m) * 1.0 + 0.02;
    float band = smoothstep(-aa, aa, m);

    vec3 col = mix(vec3(0.18, 0.22, 0.28), vec3(0.72, 0.68, 0.55), band * contrast);
    col += vec3(0.05, 0.08, 0.12) * (1.0 - band) * contrast;
    fragColor = vec4(col, 1.0);
}
