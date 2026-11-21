// Título: RGB strobe
// Autor: vladstorm
// Copied from https://www.shadertoy.com/view/4tSfRc
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define t iTime

void mainImage( out vec4 fragColor, in vec2 fragCoord ) {

	vec2 p = fragCoord.xy / iResolution.xy;
	
   float f = 3.0; //frequency
   float s = 20.; //speed    
   vec3 sh = vec3(0.,2.,4.);
    
   vec3 c = sin(f * t * s + sh) * .5 + .5;
    
   fragColor = vec4(c,1.);
}
