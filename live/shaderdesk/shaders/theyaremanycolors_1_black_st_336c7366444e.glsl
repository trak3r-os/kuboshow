// Título: theyaremanycolors 1 - black
// Autor: thefox231
// Copied from https://www.shadertoy.com/view/3lsfDN
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float hash(vec3 p3)
{
	p3  = fract(p3 * .1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    fragColor = vec4(vec3(pow(hash(vec3(fragCoord.xy, iTime)), 3.0) * 0.2 + 0.05), 1.0);
}
