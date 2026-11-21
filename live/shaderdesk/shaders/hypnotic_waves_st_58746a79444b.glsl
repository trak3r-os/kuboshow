// Título: Hypnotic Waves
// Autor: AzazelN28
// Copied from https://www.shadertoy.com/view/XtjyDK
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define PI 3.14159265

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 center = vec2(0.5,0.5);
	vec2 uv = fragCoord.xy / iResolution.xy;
    float d = distance(uv, center);
	fragColor = vec4(sin((iTime * 10.0) - d * PI * 64.0));
}
