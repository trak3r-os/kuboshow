// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a cloud pattern using Perlin noise and sine functions to create a bubbly, organic texture.
float render(vec2 _uv, float _t)
{
   return (sin( (sin(_uv.x*10.+_t)  *
                 cos(_uv.y*50.+_t)) *
                 (_uv.x*_uv.y) ));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.y * 1.25;
    float t = (iTime+1.8) * 10.5;
    float b = .5+sin( sqrt(uv.x*5.+uv.x*5.)+t*.1)*.005;
    float c = b*render(vec2(uv.x+sin((t*.2*b)*.5),uv.y*b), 30.*sin(1./uv.y)*0.03)
        	+ b*render(vec2(uv.y+sin((t*.2*b)*.5),uv.y*b), 10.*sin(1./uv.y)*0.02);
    if (c < sin(uv.x*5.+t*.1)) c *= (1.-c);
	fragColor  = vec4(c*1.25+uv.y*0.2,c*1.25,c,1.0);
    fragColor += vec4(vec3(length(uv.y*.22-c)),1.0) / .5*tan(5.*sin(1.4*sin(uv.x*5.+t*.05)*.04*sin(uv.y+mod(uv.y+t*.02,.1)*10.5 ))*3.5   );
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
