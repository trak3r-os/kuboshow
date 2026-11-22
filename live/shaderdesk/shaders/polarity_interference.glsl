// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates polarity artifacts in rendered images based on mathematical calculations and the limits of physical processor architecture.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = (23.0 + pow(iTime / 5.0, 1.5)) * (fragCoord.xy / iResolution.xy - 0.5);
    float value = uv.x * uv.y;
    float color = sin(value) * 3.0;
    if(color > 0.0) {
      fragColor = color - vec4(0,1,2,0); 
    } else {
      fragColor = -color - vec4(1,1,0,0); 
    }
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
