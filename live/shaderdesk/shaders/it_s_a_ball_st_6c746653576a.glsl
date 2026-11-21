// Título: It's a ball
// Autor: Trippler
// Copied from https://www.shadertoy.com/view/ltfSWj
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    fragColor = vec4(0,0,0,0);
    float fx = fragCoord.x-100.0;
    float fy = fragCoord.y-125.0+sin(iTime*2.0)*90.0;
    if(fx*fx+fy*fy < 1000.0)
		fragColor = vec4(uv,0.5+0.5*sin(iTime),1.0);
}
