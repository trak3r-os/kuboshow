// Título: Red Gradient
// Autor: GuntherRox
// Copied from https://www.shadertoy.com/view/ldtcD2
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
 
  float sinTime = sin(iTime);
  sinTime += 1.0;
  sinTime *= 0.5;
  
  fragColor = vec4(sinTime,0,0,1);
}


 //Red Gradient that changes

//yellow circle
