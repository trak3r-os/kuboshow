// Título: HCL Sweep
// Autor: ccorcos
// Copied from https://www.shadertoy.com/view/lsjczy
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// HSL colorspace:
// https://www.shadertoy.com/view/XljGzV
vec3 hsl2rgb( in vec3 c )
{
    vec3 rgb = clamp( abs(mod(c.x*6.0+vec3(0.0,4.0,2.0),6.0)-3.0)-1.0, 0.0, 1.0 );

    return c.z + c.y * (rgb-0.5)*(1.0-abs(2.0*c.z-1.0));
}


// GLSL Tutorial for reference:
// https://www.shadertoy.com/view/Md23DV
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
 
    // Compute swirl:
    float hue = iTime * 0.3;

    // Compute rgb:
    vec3 rgb = hsl2rgb(vec3(hue, 1.0, 0.6));
    fragColor = vec4(rgb, 1.0);
    
    
}
