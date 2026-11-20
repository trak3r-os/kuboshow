// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a complex plot of 1-z^n - log|f| using ray marching and time varying color with modulated opacity
vec2 times(vec2 a, vec2 b)
{
    float re = a.x*b.x-a.y*b.y;
    float im = a.x*b.y+a.y*b.x;
    return vec2(re, im);
}
vec2 power(vec2 a, int n)
{
    vec2 res = a;
    for(int i=0; i<n-1; i++) res=times(res,a);
    return res;
}
mat2 rm(float t)
{
    return mat2(cos(t),-sin(t),sin(t),cos(t));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (2.0*fragCoord-iResolution.xy)/iResolution.y*1.5;
    uv *=rm(iTime);
    vec2 z = vec2(1,0)-power(uv,5);
    vec3 col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));
    float a = mod(log(length(z)),0.5);
    col *= a+ 0.25*z.x/length(z)+0.75;
    fragColor = vec4(col,1.0);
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
