// Título: rainbow baby
// Autor: shi
// Copied from https://www.shadertoy.com/view/4ldBRB
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/148.0;

    // Time varying pixel color
    vec3 col = 0.5 - 1.5*tan(iTime+uv.xxx+vec3(0,2,4));

    // Output to screen
    //fragColor = vec4(1.0,0.5,0.0,1.0);
    fragColor = vec4(col,1.0);
}
