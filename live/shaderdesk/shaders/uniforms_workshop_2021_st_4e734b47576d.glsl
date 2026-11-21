// Título: Uniforms - Workshop 2021
// Autor: phathiipo
// Copied from https://www.shadertoy.com/view/NsKGWm
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#ifdef GL_ES
precision mediump float;
#endif

//uniform vec2 u_resolution;  // Canvas size (width,height)
//uniform vec2 u_mouse;       // mouse position in screen pixels
//uniform float u_time;       // Time in seconds since load

//uniform vec3 iResolution;   // viewport resolution (in pixels)
//uniform vec4 iMouse;        // mouse pixel coords. xy: current, zw: click
//uniform float iTime;        // shader playback time (in seconds)

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    fragColor = vec4(abs(sin(iTime)), 0.0, 0.0, 1.0);
}

// Other functions available
// Some of those functions are: sin(), cos(), tan(), asin(), acos(), atan(), 
// pow(), exp(), log(), sqrt(), abs(), sign(), floor(), ceil(), fract(), mod(), min(), max() and clamp().

// Play with the three channels (RGB) in different frequencies to get interesting patterns and behaviors.
