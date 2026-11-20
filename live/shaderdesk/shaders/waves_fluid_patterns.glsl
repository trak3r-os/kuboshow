// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = M P
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This is a GLSL shader code that generates an animation of waves and other fluid-like patterns using various functions such as sin, cos, norm, exp, cmpv, and others. It also uses so
#define gray(rgb) (rgb.r * 0.299 + rgb.g * 0.587 + rgb.b * 0.114)
#define cmpv(v, b) (v.x > b.x && v.y > b.y && v.x < (b.x + 1.0) && v.y < (b.y + 1.0))
#define m_p (3.14155 * (0.2 + 1.6 * mando1))
#define norm(a) (a + 1.0) * 0.5
vec2 calcAspect(vec2 iRes)
{
    vec2 aspect = vec2(float(iRes.x < iRes.y) * iRes.x / iRes.y,
					   float(iRes.y < iRes.x) * iRes.y / iRes.x);
    aspect.x += float(aspect.x == 0.0);
    aspect.y += float(aspect.y == 0.0);
    return aspect;
}
float waves(vec2 p, vec2 s, float t)
{
    p *= s * m_p;
    return norm(sin(sin(p.x - t) - p.y));
}
float radial(vec2 p, float s, float t)
{
	return norm(sin(length(p) / s - t));
}
float spiral(vec2 p, float s, float t)
{
    float e = exp(length(p)); /*can also try pow(l,l) or sqrt(l)*/
    return norm(sin((exp(length(p)) - s * atan(p.y, p.x) - t) / s));
}
float windmill(vec2 p, float c, float w, float t)
{
    float sl = sin(length(p)) * w;
    return norm(sin((atan(p.x, p.y) / (1.0 / c) - sl) + t));
}
float angles(vec2 p, float s, float t)
{
    return norm(sin(p.x * p.y / s - t));
}
float radial_waves(vec2 p, float s, vec2 w, float t)
{
    float a = atan(p.x, p.y) / (1.0 / w.x);
    return norm(sin(length(p) / s / norm(sin(a) + w.y) - t));
}
float windmill_waves(vec2 p, float c, float w, float t)
{
    float sl = sin(length(p) * w - t);
    return norm(sin((atan(p.x, p.y) / (1.0 / c) - sl) + t));
}
float spiral_waves(vec2 p, float s, float w, float t)
{
    float l = exp(sin(length(p)));
    float a = atan(p.y, p.x);
    return norm(sin((l - s * (a - sin(a * w - t) + t)) / s));
}
float double_waves(vec2 p, vec2 s, float w, float t)
{
    p *= s * m_p;
    p += norm(sin(p.y * w - t));
    return norm(sin(sin(p.x - t)  - p.y));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    vec2 aspect = calcAspect(iResolution.xy);
    vec2 auv = uv * aspect;
    const vec2 cells = vec2(3, 3);
    vec2 cell = cells * uv;
    vec2 cc = (floor(cell) + 0.5) / cells * aspect;
    vec2 v = cc - auv;
    float g = 0.0;
    if(cmpv(cell, vec2(0.0, 0.0)))
    {
        g = waves(auv, vec2(16.0, 32.0), iTime);
    }
    else if(cmpv(cell, vec2(1.0, 0.0)))
    {
        g = radial(v, 0.008, iTime);
    }
    else if(cmpv(cell, vec2(2.0, 0.0)))
    {
        g = windmill(v, 8.0, 40.0, iTime);
    }
    else if(cmpv(cell, vec2(0.0, 1.0)))
    {
        g = spiral(v, 0.008, iTime * 0.02);
    }
    else if(cmpv(cell, vec2(1.0, 1.0)))
    {
        g = angles(v, 0.0008, iTime);
    }
    else if(cmpv(cell, vec2(2.0, 1.0)))
    {
        g = radial_waves(v, 0.0005, vec2(8.0, 10.0), iTime);
    }
    else if(cmpv(cell, vec2(0.0, 2.0)))
    {
        g = double_waves(auv, vec2(16.0, 32.0), 1.2, iTime);
    }
    else if(cmpv(cell, vec2(1.0, 2.0)))
    {
        g = spiral_waves(v, 0.008, 8.0, iTime);
    }
    else if(cmpv(cell, vec2(2.0, 2.0)))
    {
        g = windmill_waves(v, 8.0, 120.0, iTime);
    }
    vec2 fc = floor(cell);
    vec3 col = norm(vec3(sin(iTime + fc.x), sin(iTime + 1.0 + fc.y), sin(iTime + 2.0 + fc.y))) * 2.0;
    #ifdef COLORED_OFF
    	col = vec3(1.0);
    #endif
    fragColor = vec4(col * g, 1.0);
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
