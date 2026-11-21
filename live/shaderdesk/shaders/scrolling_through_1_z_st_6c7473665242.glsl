// Título: Scrolling through 1/z
// Autor: DrLuke
// Copied from https://www.shadertoy.com/view/ltsfRB
// Licencia: CC-BY-4.0
// Archivo de origen: shaders21k

// This work is licensed under a Creative Commons Attribution 4.0 International License.
// https://creativecommons.org/licenses/by/4.0/


// Thanks to: https://www.shadertoy.com/view/llXBDH

vec2 cexp(vec2 z)
{
    return exp(z.x) * vec2(cos(z.y), sin(z.y));
}

vec2 clog(vec2 z)
{
    return vec2(log(length(z)), atan(z.y, z.x));
}

vec2 cpow(vec2 z, float p)
{
    return cexp(clog(z) * p);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = (fragCoord.xy *2.) / iResolution.xy - vec2(1);
    
    uv *= 1.;
    
    float tspeed = 0.4;
    float t = iTime * tspeed;
    
    vec2 graduv = -cpow(uv.yx, -2.);	// Gradient is -1/z² 
    uv = cpow(uv, -1.);					// Function is 1/z
    
    uv += t;			// Scroll view 
    
    float dex = fract(length(uv.x));	// Get x isolines
    float dey = fract(length(uv.y));	// Get y isolines
    
    // Increase width with increasing gradient (aka the lines get denser) to reduce aliasing problems
    #define W (sqrt(length(graduv))*0.02)
    
    float linex = smoothstep(0.5 - W, 0.5, dex) - smoothstep(0.5, 0.5 + W, dex);
    float liney = smoothstep(0.5 - W, 0.5, dey) - smoothstep(0.5, 0.5 + W, dey);
    
	fragColor = vec4(vec3(linex + liney), 1.);
}
