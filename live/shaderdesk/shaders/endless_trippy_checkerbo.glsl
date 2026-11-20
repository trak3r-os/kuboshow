// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates an endless trippy checkerboard pattern with a color gradient based on time and screen resolution.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
  fragColor = step(cos(reflect(mod(vec4(1.9, sign(1.8), (0.8 - (1.6 / cos(((fragCoord.y / iResolution.y) / (min(sin(1.8), 0.6) / 0.6))))), (1.7 + 1.6)), abs(vec4((fragCoord.x / iResolution.x), 0.1, iTime, 0.3))), vec4(1.2, ((fragCoord.x / iResolution.x) + 1.8), 1.5, 0.5))), vec4(log2(1.3), ((0.0 - iTime) + iTime), 0.2, inversesqrt(0.2)));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
