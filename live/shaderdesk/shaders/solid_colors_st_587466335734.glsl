// Título: Solid Colors
// Autor: Xonatron
// Copied from https://www.shadertoy.com/view/Xtf3W4
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// Matthew Doucette, Xona Games
// Thursday, January 22nd, 2015
// ----------------------------

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	fragColor = vec4(
        0.5 + 0.5*sin(iTime*2.00), // 0.0..1.0
        0.5 + 0.5*sin(iTime*3.07), // 0.0..1.0
        0.5 + 0.5*sin(iTime*5.09), // 0.0..1.0
        1.0
    );
}
