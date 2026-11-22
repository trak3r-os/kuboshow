// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Width
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This shader generates a mosaic-like pattern with distorted tiles using a custom drawing function and smoothstep interpolation, creating a dynamic and visually interesting texture.
#define antialiasing(n) n/min(iResolution.y,iResolution.x)
#define S(d,b) smoothstep(antialiasing(0.8),b,d)
#define S2(d,b) smoothstep(8.0*antialiasing(0.85),b,d)
#define PI     3.14159265
#define TWO_PI 6.28318530
vec3 DrawFigBorde(vec3 pColObj, vec3 colOut, float distObj )
{ colOut = mix(colOut,pColObj ,S2( distObj,0.0));
  colOut = mix(colOut,vec3(0.0) ,S2(abs( distObj)-0.005,0.0));
  return colOut;
}
float Hash21(vec2 p)
{
    p=fract(p*vec2(234.34,435.345));
    p+=dot(p,p+34.26);
    return fract(p.x*p.y);
}
vec3 figura01(vec2 pp, vec3 colIn, vec3 colOut)
{   vec2 p=pp;
    p = abs(p);
    float d = max(p.x,p.y);
    d =  mod(d+.1,.2)-.1;
    colOut= DrawFigBorde(colIn, colOut, (d)-0.01);
    return colOut;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{ vec2 uv = -1.0 + 2.0 * fragCoord.xy/iResolution.xy;
	uv.x *= iResolution.x/iResolution.y;
    float esc=3.0;
    uv*=esc;
    float t=iTime;
    uv=vec2(uv.x+t,uv.y +0.3*cos(0.5*t));
    vec3 col=vec3(1.0);
    vec2 gv=fract(uv)-0.5;
    vec2 id=floor(uv);
    float n=Hash21(id); 
    float n2=Hash21(id+vec2(1.0,-1.0)); 
    float width=0.1 * (0.2 + 1.6 * mando1);
    if(n<0.5) gv.x*=-1.0;
    gv.y=abs(gv.x + gv.y)*.7071;
    if(n2<0.5)
    col= figura01(gv*2.0,vec3(0.0,0.1,1.0),col)*vec3(0.0,1.0,0.5);
    else
    col= figura01(gv*2.0,vec3(0.0,0.1,1.0),col)*vec3(0.0,1.0,0.5);
    col=pow(col,  vec3(0.554545));
    fragColor = vec4(col,1.0);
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
