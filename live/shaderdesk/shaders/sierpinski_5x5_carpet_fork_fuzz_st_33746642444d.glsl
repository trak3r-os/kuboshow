// Título: Sierpinski-5x5 Carpet-fork-fuzz
// Autor: alvarobyrne
// Copied from https://www.shadertoy.com/view/3tfBDM
// Licencia: CC-BY-SA-3.0
// Archivo de origen: shaders21k

// Fork of "Sierpinski - 5x5 Carpet" by iq. https://shadertoy.com/view/XsSGRh
// 2020-08-07 15:22:20

// Created by inigo quilez - iq/2013
// License Creative Commons Attribution-ShareAlike 3.0 Unported
// https://creativecommons.org/licenses/by-sa/3.0/


// A Sierpinski Carpet like structure (2D Cantor). Instead of removing the central square 
// of a 3x3 subdivided square, in this shader I divide the square in 5x5 sub-squares and I 
// remove the four in the corners of the central one.

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    
    // unit square covering the whole screen
	vec2 z = fragCoord.xy / iResolution.xy;

    // make it all white
    float f = 1.0;
	
    // iterate	
	for( int i=0; i<4; i++ ) 
	{
        //remove subsquares (1,1), (3,1), (1,3) and (3,3)
		f *= 1.0 - step( abs(abs(z.x-(0.5+0.36475*sin(iTime+sin(iTime*3./5.))))-0.15*(1.0+sin(iTime+sin(iTime)))), 0.1 )
            *step( abs(abs(z.y-0.5+0.1*sin(iTime+sin(iTime)))-0.1*(1.0+cos(iTime+sin(iTime*7./5.)))), 0.1 );
        // scale the shole thing down by a factor of 5
		z = fract( z*5.0 );
	}
	
	fragColor = vec4( f, f, f, 1.0 );
}
