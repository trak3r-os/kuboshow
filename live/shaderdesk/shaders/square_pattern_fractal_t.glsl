// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a square pattern effect with a fractal twist
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 resolution = iResolution.xy;
    vec2 uv = ( fragCoord - resolution) / resolution.y;
    uv.x *= resolution.x / resolution.y;
    float x = uv.x;
    float y = uv.y;
    float z = sin(uv.x * 5.0) * cos(uv.y * 5.0) *5.0 ;
    float distance = sqrt(x * x + y * y + z * z);
    float l = clamp(uv.x,uv.y,0.0);
    float fractalValue = z*z*z*sin(distance *exp(l)/ (z*z * cos(iTime) * distance+sin(iTime) ));
    vec3 color = vec3(sin(fractalValue)/fractalValue);
    fragColor = vec4(fractalValue+sin(iTime)/color.x,color.y/fractalValue-cos(iTime),fractalValue-sin(iTime)/color.z, 1.0);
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
