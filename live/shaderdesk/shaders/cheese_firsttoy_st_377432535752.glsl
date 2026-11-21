// Título: cheese_FirstToy
// Autor: lokichen
// Copied from https://www.shadertoy.com/view/7t2SWR
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;

    // Time varying pixel color
    vec3 col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));
    
    col.r = cos(iTime)*0.5+0.5;
    col.g = sin(iTime)*0.5+0.5;
    col.b = cos(iTime)*0.5+0.5;

    // Output to screen
    fragColor = vec4(col,1.0);
}
