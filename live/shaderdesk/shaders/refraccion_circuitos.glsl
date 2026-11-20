// Refraccion de circuitos
// Obra original de kuboshow (Shader Desk, 2026).
// Autor: kuboshow
// Licencia: MIT
//
// Demo de texturas como iChannel: una rejilla (iChannel0) vista a traves de una lente que
// pasea por la pantalla, con aberracion cromatica, y un ruido (iChannel1) que la hace ondular.
// Cualquiera de las dos texturas se puede cambiar desde el desk (parametros ch0 y ch1).
//! iChannel0 = textura:circuitos filtro=mipmap borde=repetir
//! iChannel1 = textura:ruido_fbm_cobalto filtro=lineal borde=repetir

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = fragCoord / iResolution.xy;
    float asp = iResolution.x / iResolution.y;
    vec2 p = (uv - 0.5) * vec2(asp, 1.0);

    // el ruido fluye despacio y desplaza la rejilla
    vec2 onda = texture(iChannel1, p * 0.45 + vec2(0.021, 0.013) * iTime).rg - 0.5;

    // lente: dentro de ella la rejilla se ensancha y se desvia (refraccion)
    vec2 c = vec2(0.30 * asp * cos(iTime * 0.55), 0.26 * sin(iTime * 0.83));
    vec2 q = p - c;
    float r = length(q);
    float lente = smoothstep(0.34, 0.0, r);
    vec2 g = p * 1.25 + vec2(0.05 * iTime, 0.0) + onda * 0.12 - q * lente * 0.55;

    // aberracion cromatica: cada canal de color lee la rejilla con un desplazamiento distinto
    float ab = 0.010 + 0.035 * lente;
    vec3 col = vec3(texture(iChannel0, g + q * ab * 2.0).r,
                    texture(iChannel0, g).g,
                    texture(iChannel0, g - q * ab * 2.0).b);

    // paleta: el matiz del desk gira los colores de la textura
    float a = hue * 6.28318;
    // rotacion de matiz (matriz hueRotate de SVG, escrita por filas)
    mat3 giro = transpose(mat3(0.213, 0.715, 0.072, 0.213, 0.715, 0.072, 0.213, 0.715, 0.072))
              + cos(a) * transpose(mat3(0.787, -0.715, -0.072, -0.213, 0.285, -0.072, -0.213, -0.715, 0.928))
              + sin(a) * transpose(mat3(-0.213, -0.715, 0.928, 0.143, 0.140, -0.283, -0.787, 0.715, 0.072));
    col = clamp(giro * col, 0.0, 1.0);

    // borde brillante de la lente y vineta
    col += vec3(0.25, 0.45, 0.6) * smoothstep(0.012, 0.0, abs(r - 0.34)) * 0.6;
    col *= 1.0 - 0.55 * dot(p, p) / (asp * asp * 0.25 + 0.25);

    fragColor = vec4(col, 1.0);
}
