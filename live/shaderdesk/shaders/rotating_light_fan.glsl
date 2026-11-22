// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates rotating lights with a smoothstep gradient and adds them to the background color using the spinlight function.
vec3 spinlight(vec2 p){
    float a = atan(p.y, p.x)+ sin(iTime*1.5)*3.0;
    float l = length(p)*0.08;
    float g = smoothstep(-.95, -.05, cos(a*6.0))*0.06;
    float lightshine = 1.0-smoothstep(g-0.02,g+0.03, l*1.1);
    vec3 outcolor =  vec3(lightshine)*vec3(1.0,1.0,1.0);
    return outcolor;
    }
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    uv = uv*2.0 - 1.0;
    uv.x = uv.x*iResolution.x/iResolution.y;    
    vec3 bgcolor = vec3(0.1,0.1,0.1);
    bgcolor+=spinlight(vec2(uv.x, uv.y));
	fragColor = vec4(bgcolor,1.0);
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
