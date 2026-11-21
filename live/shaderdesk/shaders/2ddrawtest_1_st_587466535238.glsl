// Título: 2dDrawTest_1
// Autor: gcorallo
// Copied from https://www.shadertoy.com/view/XtfSR8
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    
    vec2 uv = fragCoord.xy / iResolution.xy;
    
    vec3 rgb = vec3(0.,0.,0.);
	
	
	float time = iTime*.1;	
	
	float f = iResolution.x/iResolution.y; 


	float s = .3;

	vec2 pos  = mod( vec2(uv.x*f,uv.y)+vec2(time,0.) , vec2(s,s))- vec2(s*.5,s*.5);
	vec2 pos2  = mod( vec2(uv.x*f,uv.y)+vec2(-time,s*.5), vec2(s,s))- vec2(s*.5,s*.5);
	float d1 =dot(pos,pos)*uv.x*1000.;
	float d2 =dot(pos2,pos2)*(1000.-uv.x*1000.);

	rgb.r+=(1.-step(0.0015*iResolution.x, d1 ))*(1.-uv.x);
	rgb.g+=(1.-step(0.0015*iResolution.x, d2 ))*uv.x;

	rgb.b = (rgb.r+rgb.g)*  (uv.y*.7+.3);

	fragColor = vec4(rgb,1.) ;
    
    
   
}
