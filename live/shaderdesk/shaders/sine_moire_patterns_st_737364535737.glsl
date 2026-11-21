// Título: sine moire patterns
// Autor: izutionix
// Copied from https://www.shadertoy.com/view/ssdSW7
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (sin(fragCoord+iTime*.05)*(10.*iTime+1024.)-.5*iResolution.xy)/iResolution.y;
    fragColor = vec4(smoothstep(1., 0., 64.*abs(length(uv)-.4)));
}
