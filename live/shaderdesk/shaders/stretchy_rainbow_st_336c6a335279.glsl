// Título: Stretchy Rainbow
// Autor: cdgiessen
// Copied from https://www.shadertoy.com/view/3lj3Ry
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    
    float str = tan(uv.x*10.0 + sin(uv.x*5.0 + iTime) + sin(iTime)) ;
    if(str > 2.0)
        fragColor = vec4(1.0,0.0,0.0,0.0);
    else if(str > 0.8)
        fragColor = vec4(1,0.5,0.0,0.0);
    else if(str > 0.25)
        fragColor = vec4(1.0,1.0,0.0,0.0);
    else if(str > -0.25)
        fragColor = vec4(0.0,1.0,0.0,0.0);
    else if(str > -0.8)
        fragColor = vec4(0.0,0.8,1.0,0.0);
    else if(str > -2.0)
        fragColor = vec4(0.0,0.0,1.0,0.0);
    else 
        fragColor = vec4(0.5,0.0,1.0,0.0);
      
    
    
}
