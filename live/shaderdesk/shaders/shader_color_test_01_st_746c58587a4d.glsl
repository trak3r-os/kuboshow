// Título: Shader Color Test #01
// Autor: sillylab
// Copied from https://www.shadertoy.com/view/tlXXzM
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

vec3 firstColor = vec3(0.912,0.052,0.328);
vec3 secondColor = vec3(1.000,0.984,0.009);
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
	vec3 mainColor = vec3(0.0);
    
    float pct = abs(sin(iTime * 50.0));
    mainColor = mix(firstColor, secondColor, pct);
    
    fragColor = vec4(mainColor, 1.0);
}
