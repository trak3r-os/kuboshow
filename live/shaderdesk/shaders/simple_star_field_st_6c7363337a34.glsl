// Título: Simple star field
// Autor: bjarkeck
// Copied from https://www.shadertoy.com/view/lsc3z4
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define STARDISTANCE 150.
#define STARBRIGHTNESS 0.5
#define STARDENSITY 0.05

float hash13(vec3 p3)
{
	p3  = fract(p3 * vec3(.1031,.11369,.13787));
    p3 += dot(p3, p3.yzx + 19.19);
    return fract((p3.x + p3.y) * p3.z);
}

float stars(vec3 ray)
{
    vec3 p = ray * STARDISTANCE;
    float h = hash13(p);
    float flicker = cos(iTime * 1. + hash13(abs(p) * 0.01) * 13.) * 0.5 + 0.5;
    float brigtness = smoothstep(1.0 - STARDENSITY, 1.0, hash13(floor(p)));
    return smoothstep(STARBRIGHTNESS, 0., length(fract(p) - 0.5)) * brigtness * flicker;
}

vec3 camera(vec2 fragCoord)
{
	vec3 ray = normalize(vec3( fragCoord.xy-iResolution.xy*.5, iResolution.x));
    vec2 angle = vec2(3. + iTime * -0.01, 10. + iTime * 0.10);
    vec4 cs = vec4(cos(angle.x), sin(-angle.x), cos(angle.y), sin(angle.y));
    ray.yz *= mat2(cs.xy,-cs.y,cs.x); 
    ray.xz *= mat2(cs.zw,-cs.w,cs.z); 
    return ray;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec3 ray = camera(fragCoord);
    float s = stars(ray);
	fragColor = vec4(s, s ,s ,1.0);
}
