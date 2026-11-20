// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a smooth gradient transition using the sine function and time variable in the fragment shader.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float time=iTime*.5;
    vec2 uv = -1.0 + 2.0 * fragCoord/iResolution.xy;
    uv.x *= iResolution.x/iResolution.y;
	float c=length(uv);
    float r,g,b;
    float d=3.+sin(time*.5)*3.5;
    c=smoothstep(.125,.95,c);
    r=sin(time+(c+sin(1.+time+uv.y*.5))*d);
    g=sin(time+(c+sin(1.75+time+uv.y*.5))*d);
    b=sin(time+(c+sin(2.25+time+uv.y*.5))*d);
    fragColor = vec4(vec3(r,g,b)+(c-.5+sin(time*120.)*.04),1.0);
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
