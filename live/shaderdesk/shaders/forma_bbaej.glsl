// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a wavy effect on the image using sine functions to vary the pixel color based on normalized pixel coordinates.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 coord = fragCoord/iResolution.xy;
    float color = 0.0;
    color += sin(coord.x * 50.0 + cos(iTime + coord.y * 10.0 + sin(coord.x * 50.0 + iTime * 2.0))) * 2.0;
    color += cos(coord.x * 20.0 + sin(iTime + coord.y * 10.0 + cos(coord.x * 50.0 + iTime * 2.0))) * 2.0;
    color += sin(coord.x * 30.0 + cos(iTime + coord.y * 10.0 + sin(coord.x * 50.0 + iTime * 2.0))) * 2.0;
    color += cos(coord.x * 10.0 + sin(iTime + coord.y * 10.0 + cos(coord.x * 50.0 + iTime * 2.0))) * 2.0;
    fragColor = vec4(vec3(color + coord.y, color + coord.x, color), 1.0);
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
