// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Scale
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that demonstrates aliasing and uses jittered sampling to break up the aliases, with a time-varying scale for zooming in and out.
#define TIME_VARYING_SCALE 1
#define JITTERED_SAMPLING 0
float rand(vec2 co){
    return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 pix = fragCoord.xy;
#if TIME_VARYING_SCALE
    float scale = ((-cos(iTime*0.2))*0.5+0.5)*0.2+0.01;
#else
    float scale = 0.04 * (0.2 + 1.6 * mando1);
#endif
    vec2 uv = (fragCoord.xy - vec2(0.0,0.5*iResolution.y)) * scale;
#if JITTERED_SAMPLING
    vec2 jitter = vec2(rand(uv) - 0.5, rand(uv*uv) - 0.5)*1.0;
    uv += jitter * scale;
#endif
    float r = sin(uv.x*uv.x + uv.y*uv.y)*0.5+0.5;
	fragColor = vec4(r,r,r,1.0);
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
