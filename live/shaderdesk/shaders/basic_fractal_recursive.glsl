// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Radius
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a basic fractal pattern using a recursive algorithm with different shapes and color gradients based on user-defined parameters.
const int maxIterations = 5;
#define radius (.5 * (0.2 + 1.6 * mando1))
mat2 rot(float a)
{
    float c=cos(a);float s=sin(a);
    return mat2(c,-s,s,c);
}
float sdEquilateralTriangle( in vec2 p )
{
    const float k = sqrt(3.0);
    p.x = abs(p.x) - 1.0;
    p.y = p.y + 1.0/k;
    if( p.x+k*p.y>0.0 ) p = vec2(p.x-k*p.y,-k*p.x-p.y)/2.0;
    p.x -= clamp( p.x, -2.0, 0.0 );
    return -length(p)*sign(p.y);
}
float sdHexagon( in vec2 p, in float r )
{
    const vec3 k = vec3(-0.866025404,0.5,0.577350269);
    p = abs(p);
    p -= 2.0*min(dot(k.xy,p),0.0)*k.xy;
    p -= vec2(clamp(p.x, -k.z*r, k.z*r), r);
    return length(p)*sign(p.y);
}
float scene_d(vec2 p)
{
    #ifdef ORIGINAL
    return length(p)-radius;
    #else
    return sdHexagon(p, 1.);
    #endif
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = (2.*fragCoord-iResolution.xy)/iResolution.y;
	for(int i = 0; i < maxIterations; i++)
    {
        uv = abs(uv);
        uv = 2.*uv-1.;
        uv = rot(iTime)*uv;
	}
    #ifdef UVS
    vec3 col = vec3(uv, 0.);
    #else
    float d = scene_d(uv);
    #ifdef ORIGINAL
    float mask = 1.-smoothstep(0., .01, d);
    vec3 col = vec3(mask);
    #else
    float mask = 1.-smoothstep(0., 10., d);
    vec3 col = vec3(uv*mask+uv.yx,0.);
    #endif
    #endif
	fragColor = vec4(col, 1.);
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
