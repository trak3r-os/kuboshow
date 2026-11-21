// Título: Color Mixing
// Autor: Heavybrush
// Copied from https://www.shadertoy.com/view/llVXRW
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    
    vec3 magenta = vec3(1.0,0.0,1.0);
    vec3 cyan = vec3(0.0,1.0,1.0);
    
    vec3 color = vec3(0.0);
    color = mix(magenta,cyan,abs(sin(iTime)));
    
    float alpha = 1.0;
    
	fragColor = vec4(color,alpha);
}
