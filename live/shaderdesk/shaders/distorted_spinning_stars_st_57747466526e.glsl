// Título: Distorted Spinning Stars
// Autor: gaboose
// Copied from https://www.shadertoy.com/view/WttfRn
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define HASHSCALE1 .1031

// From Dave_Hoskins (https://www.shadertoy.com/view/4djSRW)
float hash12(vec2 p)
{
	vec3 p3  = fract(vec3(p.xyx) * HASHSCALE1);
    p3 += dot(p3, p3.yzx + 19.19);
    return fract((p3.x + p3.y) * p3.z);
}

const float PI = 3.1415;

// From HuaTham (https://stackoverflow.com/a/26070411)
float atan2(in float y, in float x)
{
    bool s = (abs(x) > abs(y));
    return mix(PI/2.0 - atan(x,y), atan(y,x), s);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 centerD = vec2(.2, .8) * iResolution.y;
    vec2 centerA = vec2(-.2, 0.) * iResolution.y;
    
    vec2 rCoord = vec2(
        distance(fragCoord, centerD),
        atan2(fragCoord.x-centerA.x, fragCoord.y-centerA.y)
    );
    
    rCoord.y -= iTime*0.1;
    
    vec2 rCoordFloor = vec2(floor(rCoord.x *0.75), 0.);
    rCoordFloor.y = floor(rCoord.y * 20. * pow(rCoordFloor.x, 0.5));
    
    float v = pow(hash12(rCoordFloor*100.), 200.);
    
    vec3 col = vec3(v);

    fragColor = vec4(col,1.0);
}
