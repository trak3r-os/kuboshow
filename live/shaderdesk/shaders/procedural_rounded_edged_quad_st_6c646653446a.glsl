// Título: Procedural Rounded Edged Quad
// Autor: ShadyBen
// Copied from https://www.shadertoy.com/view/ldfSDj
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

const float PI = 3.14159265;
    
// from http://www.iquilezles.org/www/articles/distfunctions/distfunctions.htm
float udRoundBox( vec2 p, vec2 b, float r )
{
    return length(max(abs(p)-b+r,0.0))-r;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // setup
    float t = 0.2 + 0.2 * sin(mod(iTime, 2.0 * PI) - 0.5 * PI);
    float iRadius = min(iResolution.x, iResolution.y) * (0.05 + t);
    vec2 halfRes = 0.5 * iResolution.xy;

    // compute box
    float b = udRoundBox( fragCoord.xy - halfRes, halfRes, iRadius );
    
    // colorize (red / black )
	vec3 c = mix( vec3(1.0,0.0,0.0), vec3(0.0,0.0,0.0), smoothstep(0.0,1.0,b) );
        
    fragColor = vec4( c, 1.0 );
}
