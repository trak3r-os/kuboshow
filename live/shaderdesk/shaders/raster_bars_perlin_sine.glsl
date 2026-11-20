// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates raster bars using Perlin noise and sine functions to generate a gradient effect with alpha blending.
#define PI 3.1415926536897932
float rand(vec2 co){
    return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453);
}
float dsin(float val)
{
    return sin(radians(val));
}
float clamps(float val)
{
    return clamp(val,0.,1.);
}
float randfade(vec2 co, float time){
    float a = fract(sin(dot(co.xy+1. ,vec2(12.9898,78.233))) * 43758.5453);
    float b = fract(sin(dot(co.xy+2. ,vec2(12.9898,78.233))) * 43758.5453);
    float c = fract(sin(dot(co.xy+3. ,vec2(12.9898,78.233))) * 43758.5453);
    return mix(a,b+clamps(mix(0.,c,sin(time/2.))),(sin(time)/2.)+0.5);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    float time = iTime;
    float noisebg = 1.-(length(uv-0.5)-randfade(uv,time)*sin((uv.y*5.+uv.x)+(uv.x*3.+(uv.y*uv.y*6.))+time));
    vec3 bg = clamp(vec3(pow(noisebg,0.2),noisebg*1.5,noisebg),0.,1.);
    float ypos = sin(time)/1.;
    float size = 5. * (0.2 + 1.6 * mando1);
    vec2 uv1 = ((uv-0.5)*size)+0.5;
    vec2 rasterbar = vec2(dsin((uv1.y*180.)+(ypos*180.)),1.-clamps(float(uv1.y>(1.-ypos))+float(uv1.y<(0.-ypos))));
    ypos = sin(time*3.)/1.1;
    vec2 rasterbar2 = vec2(dsin((uv1.y*180.)+(ypos*180.)),1.-clamps(float(uv1.y>(1.-ypos))+float(uv1.y<(0.-ypos))));
    ypos = sin(time*2.)/0.7;
    vec2 rasterbar3 = vec2(dsin((uv1.y*180.)+(ypos*180.)),1.-clamps(float(uv1.y>(1.-ypos))+float(uv1.y<(0.-ypos))));
    vec3 colors = vec3(clamp(bg-rasterbar.g-rasterbar2.g-rasterbar3.g,0.,1.))+vec3(mix(0.,rasterbar.r,rasterbar.g),mix(0.,rasterbar2.r,rasterbar2.g)-rasterbar.g,((mix(0.,rasterbar3.r,rasterbar3.g))-rasterbar.g)-rasterbar2.g);
	fragColor = vec4(colors,1.);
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
