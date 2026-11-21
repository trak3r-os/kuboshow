// Título: Scanline Loading Screen
// Autor: warptarium
// Copied from https://www.shadertoy.com/view/tlVBRy
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define RED vec3(1.0, 0.0, 0.0)
#define GREEN vec3(0.0, 1.0, 0.0)
#define BLUE vec3(0.0, 0.0, 1.0)

float plot(vec2 uv, float pct)
{    
   return  smoothstep( pct-0.01, pct, uv.y) -
           smoothstep( pct, pct+0.01, uv.y);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;  
    
    //square sin to get 0 : 1 instead of 1 : -1
    float y = pow(sin(iTime), 2.0);
    
    vec3 color = vec3(0);
    
    float line = plot(uv, y);

    color = (1.0 - line) * color + line * GREEN;

    // Output to screen
    fragColor = vec4(color,1.0);
}
