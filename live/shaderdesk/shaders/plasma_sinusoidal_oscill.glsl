// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a plasma effect with sinusoidal oscillations in the x and y directions.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    float factor1 = 5.0;
    float factor2 = 6.0;
    float blah =(sin(uv.y*factor2-iTime))+sin(uv.x*factor1-iTime*2.0);
    float blah2 =(sin(uv.x*factor2-iTime*2.0))+sin(uv.y*factor1-iTime*2.0);
	fragColor = vec4(uv, uv.y, 1.0) +
        		   vec4(blah-0.5,blah-0.5,blah+0.5,1.0)*
        		   vec4(blah2-0.5,blah2+0.3,blah2,1.0);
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
