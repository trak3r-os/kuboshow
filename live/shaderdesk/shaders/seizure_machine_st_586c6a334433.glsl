// Título: Seizure Machine
// Autor: jackdavenport
// Copied from https://www.shadertoy.com/view/Xlj3D3
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    float x = 1. * abs(sin(iTime * 1000.));
    fragColor = vec4(x);
    
}
