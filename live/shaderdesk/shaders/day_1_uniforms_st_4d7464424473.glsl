// Título: Day 1: Uniforms
// Autor: sdesai
// Copied from https://www.shadertoy.com/view/MtdBDs
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    fragColor = vec4(abs(sin(iTime)),0.9,0.0,1.0);
}
