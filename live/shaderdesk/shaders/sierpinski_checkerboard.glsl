// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Square Width
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a fractal pattern using the Sierpinski triangle algorithm with a checkerboard texture.
#define MAX_ITER 10.
#define PI 3.14159
#define EPSILON 0.01
#define SQUARE_WIDTH (64. * (0.2 + 1.6 * mando1))
int square(float x,float d)
{
    return int(step(fract(x/2.),d));
}
int checker(vec2 uv)
{
    return 2*square(uv.x+float(square(uv.y,.5)),0.5)-1;
}
int fractal(vec2 uv, float d)
{
    float c = 2.*d;
    return 1-2*square(uv.x-c,d)*square(uv.y-c,d);
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    float time = pow(sin(float(iFrame)/180.*PI),2.)*2.;
    float zoom = exp2(time*(1.5+EPSILON));
	vec2 uv = fragCoord.xy/SQUARE_WIDTH/zoom;
    int lum = checker(uv);
    float level = 2.5*time-1.;
    for (float i=0.; i<MAX_ITER; i++)
    {
    	if ( i>level ) break;
        lum *= fractal(2.*pow(3.,i)*uv,1./3.);
    }
    lum *= fractal(2.*pow(3.,ceil(level))*uv,1./3.*fract(level));
	fragColor = vec4(vec3(float(lum)),1);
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
