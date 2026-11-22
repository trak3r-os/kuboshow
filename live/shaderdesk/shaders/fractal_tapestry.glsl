// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Param
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A 2D fractal shader that uses a modified formula to generate an image with self-similar patterns, based on the input parameter.
#define param (0.63 * (0.2 + 1.6 * mando1))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 p = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    p *= 4.0;
	p = mod(p,4.0)-2.0;
    for(int i=0; i<4; i++)
    {
    	p = abs(p)/dot(p,p)-param; 
    	p *= 2.0;
    }
    p /= 2.0;
    float de = abs(dot(p,vec2(cos(iTime),sin(iTime))));
 	fragColor = vec4(vec3(de),1.0);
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
