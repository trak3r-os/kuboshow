// Título: wolf 3D
// Autor: Natthan
// Copied from https://www.shadertoy.com/view/4dcSR2
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define PI (3.1415926535897932384626433832795028841971693993751058209749445923078164062862)

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
	fragColor = vec4(sin(iTime),
                     sin(iTime + 2. /3. * PI),
                     sin(iTime + 4. /3. * PI), 1);
   
    /*fragColor = vec4(uv,0.5+0.5*sin(iTime),1.0);*/
}
