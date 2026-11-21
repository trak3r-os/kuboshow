// Título: Green Scanner
// Autor: Heavybrush
// Copied from https://www.shadertoy.com/view/MlVSRW
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define PI 3.14159265359

float plot(vec2 uv,float pct) {
	return smoothstep(pct - 0.01,pct,uv.y) - smoothstep(pct,pct + 0.01, uv.y);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord.xy / iResolution.xy;
    
    float y = abs(sin(iTime));
    vec3 color = vec3(0.0,y,0.0);
    
    float pct = plot(uv,y);
    color = (1.0 - pct) * color + pct * vec3(-0.5,0.5,0.0);
    
    float alpha = 1.0;
    
	fragColor = vec4(color,alpha);
}
