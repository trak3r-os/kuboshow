// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Tunnel Depth
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a mesmerizing celestial tunnel with swirling colors and dynamic patterns
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 p = (2.0 * fragCoord - iResolution.xy) / min(iResolution.y, iResolution.x);
    vec2 uv = p * 2.0;
    float time = iTime * 0.5;
    float tunnelDepth = 5.0 * (0.2 + 1.6 * mando1);
    vec3 color = vec3(0.1);
    vec2 tunnelCenter = vec2(sin(time), cos(time)) * 0.5;
    float distanceToCenter = length(uv - tunnelCenter) * 2.0;
    float tunnel = mod(distanceToCenter - time * 3.0, tunnelDepth);
    color += vec3(0.5 + 0.5 * cos(tunnel * 3.14159));
    float pattern = cos(uv.x * 10.0 + time) * sin(uv.y * 20.0 + time);
    color += vec3(0.2 * pattern);
    vec3 palette[5] = vec3[5](
        vec3(0.988, 0.325, 0.369),
        vec3(0.992, 0.671, 0.267),
        vec3(0.976, 0.831, 0.329),
        vec3(0.263, 0.792, 0.698),
        vec3(0.239, 0.345, 0.686)
    );
    int paletteIndex = int(mod(time * 2.0, 5.0));
    color *= palette[paletteIndex];
    fragColor = vec4(color, 1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
