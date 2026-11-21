// Título: xor pattern test
// Autor: hikiko
// Copied from https://www.shadertoy.com/view/Nd33R4
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    int xor = (int(fragCoord.x) ^ int(fragCoord.y));
    float r = float((xor * 2) & 0xff) / 255.0;
    float g = float((xor * 4) & 0xff) / 255.0;
	float b = float((xor * 8) & 0xff) / 255.0;
    
    vec3 col = vec3(r, g, b);
	fragColor = vec4(col, 1.0);
}	


/* See also: the 88 chars version in the comments!! */
