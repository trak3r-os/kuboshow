// Título: graprog_ilas
// Autor: ilaschino
// Copied from https://www.shadertoy.com/view/MlBfDh
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

vec4 color(){
  	vec4 color1 = vec4(1,0,0,0);
    vec4 color2 = vec4(0.79,0.55,0.52,0.97);
    float num1 = 1.0 * (((sin(4.0 *iTime) + 1.0) / 2.0));
    float num2 = 0.60 * (((sin(0.5 *iTime) + 3.0) / 5.0));
    float num3 = 0.93 * (((sin(4.0 *iTime) + 2.0) / 7.0));
    
    
 	return vec4(num1,num2,num3,0);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	//vec2 uv = fragCoord.xy / iResolution.xy;
	//fragColor = vec4(uv,0.5+0.5*sin(iTime),1.0);
    
    fragColor = color();
   
}
