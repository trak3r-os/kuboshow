// Título: Forever Loading.
// Autor: dreamraster
// Copied from https://www.shadertoy.com/view/stjXDz
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// Based on https://www.shadertoy.com/view/Xd3cR8
#define PI 3.14159
#define SPEED 4.0
#define WIDTH 0.008
#define RADIUS 0.04

#define aa 2.0 / min(iResolution.x,iResolution.y)

vec2 remap(vec2 coord) 
{
	return coord / min(iResolution.x,iResolution.y);
}

float circle(vec2 uv, vec2 pos, float rad) 
{
	return 1.0 - smoothstep(rad,rad+0.005,length(uv-pos));
}

float ring(vec2 uv, vec2 pos, float innerRad, float outerRad)
{
	return (1.0 - smoothstep(outerRad,outerRad+aa,length(uv-pos))) * smoothstep(innerRad-aa,innerRad,length(uv-pos));
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = remap(fragCoord.xy);
    uv -= vec2(0.94 / iResolution.y * iResolution.x,0.10);
    
    float geo = ring(uv,vec2(0.0),RADIUS-WIDTH,RADIUS);
    float rot = -iTime * SPEED;
    uv *= mat2(cos(rot), sin(rot), -sin(rot), cos(rot));
    float a = atan(uv.x,uv.y)*PI*0.05 + 0.5;
    a = max(a,circle(uv,vec2(0.0,-RADIUS+WIDTH/2.0),WIDTH/2.0));
    fragColor = vec4(0, a*geo, a*geo, a*geo);
}
