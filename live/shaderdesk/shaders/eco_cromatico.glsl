// Eco cromatico
// Obra original de kuboshow (Shader Desk, 2026).
// Autor: kuboshow
// Licencia: MIT
//
// Demo de buffers multipaso con realimentacion: el Buffer A se lee a si mismo (iChannel0 =
// fotograma anterior), lo gira y lo acerca un pelin al centro, lo oscurece y le suma tres
// luces que orbitan; el matiz del rastro rota en cada fotograma. La pasada final solo
// presenta el buffer con un tono suave. El desvanecimiento esta calculado por fotograma
// (el show va a un ritmo fijo), no por segundo.

//! pasada A
//! iChannel0 = buffer:A filtro=lineal borde=sujeto

// luz suave de un punto: 1 en el centro, 0 lejos
float luz(vec2 p, vec2 c, float radio)
{
    vec2 d = p - c;
    return exp(-dot(d, d) / (radio * radio));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = fragCoord / iResolution.xy;
    float asp = iResolution.x / iResolution.y;
    vec2 p = (uv - 0.5) * vec2(asp, 1.0);

    // fotograma anterior girado y ampliado hacia el centro (un tunel de ecos)
    float ang = 0.018 * sin(iTime * 0.4) + 0.006;
    float cs = cos(ang), sn = sin(ang);
    vec2 q = mat2(cs, -sn, sn, cs) * p * 0.985;
    vec3 prev = texture(iChannel0, q / vec2(asp, 1.0) + 0.5).rgb;

    // el matiz del rastro rota un poco en cada fotograma (rotacion alrededor del eje gris)
    float h = 0.07;
    float c = cos(h), s = sin(h);
    float k = (1.0 - c) / 3.0, w = 0.57735 * s;
    mat3 giro = mat3(c + k, k + w, k - w,
                     k - w, c + k, k + w,
                     k + w, k - w, c + k);
    prev = min(giro * prev, vec3(3.0)) * 0.955;

    // tres luces orbitando a distinto ritmo; su color parte del matiz del desk
    vec3 nueva = vec3(0.0);
    for (int i = 0; i < 3; i++) {
        float fi = float(i);
        float t = iTime * (0.45 + 0.17 * fi) + fi * 2.094;
        vec2 c0 = vec2(0.30 * asp * cos(t), 0.30 * sin(t * 1.31 + fi));
        vec3 tono = 0.5 + 0.5 * cos(6.28318 * (hue + fi / 3.0) + vec3(0.0, 2.094, 4.189));
        nueva += tono * luz(p, c0, 0.028);
    }

    fragColor = vec4(prev + nueva * 0.9, 1.0);
}

//! pasada imagen
//! iChannel0 = buffer:A

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = fragCoord / iResolution.xy;
    vec3 col = texture(iChannel0, uv).rgb;
    col = 1.0 - exp(-col * 1.6);                  // tono suave: las luces no se queman
    col *= 1.0 - 0.35 * dot(uv - 0.5, uv - 0.5) * 2.0;
    fragColor = vec4(col, 1.0);
}
