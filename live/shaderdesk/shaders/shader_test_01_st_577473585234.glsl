// Título: Shader Test #01
// Autor: sillylab
// Copied from https://www.shadertoy.com/view/WtsXR4
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
	
    float newTime = iTime*500.0;
    // Time varying pixel color
    vec3 col = vec3(abs(sin(newTime)),0.0, 0.0);

    // Output to screen
    fragColor = vec4(col,1.0);
}
