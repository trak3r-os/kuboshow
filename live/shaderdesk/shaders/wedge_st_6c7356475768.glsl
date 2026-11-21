// Título: Wedge
// Autor: sillsm
// Copied from https://www.shadertoy.com/view/lsVGWh
// Licencia: MIT
// Archivo de origen: shaders21k

// Max Sills 2016
// Licensed under the MIT license.
#define PI 3.14159265359

float radToAngle(float r){
    return mod(r *(180./PI), 360.);
}

float wedge(float low, float high, float current){ 
    float midpoint = mod(high-low,360.)/2.;        
    float a        = mod(current - low,360.);   
    return clamp(abs(midpoint - a)/midpoint, 0., 1.) ;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy - vec2(0.5,0.5);

    //Calculate the angle from the center.
    float angle = atan(uv.y,uv.x);
    float time = iTime * 100.;
    fragColor = vec4(0.3);
    fragColor = mix(vec4(1.), fragColor, wedge(time, time+20., radToAngle(angle)));
}
