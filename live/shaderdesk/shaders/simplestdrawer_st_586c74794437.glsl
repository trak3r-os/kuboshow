// Título: SimplestDrawer
// Autor: dmitrico
// Copied from https://www.shadertoy.com/view/XltyD7
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xx;
    vec2 zw = iMouse.xy/iResolution.xx;
    float e = 10./iResolution.x;

    // Time varying pixel color
    vec3 col ;//= vec3(0.,0.,0.);
    if (iTime <= 1.)
    {
    	col = vec3(0.);
        fragColor = vec4(col,1.0);
        return;
    }
    if (length(uv-zw) > e)
    {
	    discard;
    }
    col = vec3(1.,1.,1.);
    // Output to screen

    fragColor = vec4(col,1.0);
}
