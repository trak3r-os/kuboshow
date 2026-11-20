// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = S
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that applies a Mandelbrot set distortion effect to the image using broken formula and cosine/sine functions.
#define S (2. * (0.2 + 1.6 * mando1))
#define PI 3.141592
#define sqz iTime*123./60.*.5
void mdb(inout vec2 uv){
    uv.x = uv.x > 1. ? 2. -uv.x:uv.x;
    uv.x = uv.x < -1. ? -2. -uv.x:uv.x;
    uv.y = uv.y > 1. ? 2. -uv.y:uv.y;
    uv.y = uv.y < -1. ? -2. -uv.y:uv.y;
    uv = length(uv) < .5 ? uv * 4.:uv;
    uv = length(uv) < 1. ? uv /(length(uv)*length(uv)) : uv;
    uv = uv *S + vec2(cos(iTime+fract(sqz)),sin(iTime-fract(sqz)));
}
mat2 r(float a){
    float c=cos(a),s=sin(a);
    return mat2(c,s,-s,c);
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = (fragCoord.xy -.5* iResolution.xy) /iResolution.y;
    uv +=vec2(sin(sqz*.1)*.5+fract(sqz*.25),cos(sqz*.1)*.5);
    uv *=2.;
    mdb(uv);
    uv*=r(PI/4.);
    mdb(uv);
    uv*=r(PI/4.);
    mdb(uv);
    uv*=r(PI/4.+fract(sqz*.5));
    float d = length(uv)-1.1;
    d = max(abs(uv.x)-.01,.0) - max(abs(uv.y),0.);
    d = smoothstep(0.1,0.2,d);
    vec3 col = vec3(d);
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
