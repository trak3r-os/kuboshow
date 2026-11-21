// Título: MCG: Ellipse
// Autor: tale3d
// Copied from https://www.shadertoy.com/view/wssSRX
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
    //////////////////////////////////////////////////////
    //Starting the common section
    //The lines above are the same for most of the examples. 
    //Basically it is a mapping between pixel coordinates and world coordinates.
    //We discuss coordinates systems soon. 
    //
    //taking pixel coordinates in the uv space, range [0,1]
	vec2 uv = fragCoord.xy / iResolution.xy;
    //map pixel coordinates to [-1,1]
    vec2 c = 2.0 * uv - 1.0;
    //adjust coordinates given an aspect ratio
    float aspect_ratio = iResolution.x/iResolution.y;
    c.x *= aspect_ratio;
    //
    //End of the common section
    ///////////////////////////////////////////////////////

    //Adding more to the common section:
    //This example has a mouse as an input device.
    //The mouse coordinates are taking in uv space, and then is modified in the same way
    //  as the pixel coordinates (see above). 
    vec2 mouse = 2.0*(iMouse.xy / iResolution.xy) - vec2(1.0,1.0);
    mouse.x *= aspect_ratio;


    //Background colour (default)
    vec3 colour = vec3(1.0,1.0,1.0);

    //For parametric representation we can generate the point for the given value of t
    //As we are in the example that works for all the pixels, the idea of visualising that
    //   might be the following: make t time-dependent and visualise the point that
    //   corresponds to the value of t.

    //Ellipse, parametric definition
    vec2 centre = vec2(0.1,0.1);
    float t = iTime;
    float a = 1.0, b = 0.6;
	vec2 parametric = centre + vec2(a*cos(t), b*sin(t));
    
    //as previously, if the point is close enough to the given pixel, we colour it blue
    if (dot(c-parametric, c-parametric) < 0.001) colour = vec3(0.0,0.0,1.0);

    //now the implicit equation: we use one of the equations from the lecture
    float implicit = (c.x-centre.x)*(c.x-centre.x)/(a*a) + (c.y-centre.y)*(c.y-centre.y)/(b*b)-1.0;

    //if it is equal to 0, then we are on our straight line, but as we work with pixels 
    //   which might be slightly off, we use proximity test once again.
    if (abs(implicit) < 0.01) colour = vec3(0.0,0.0,0.0);     //Colour the line black.     
    
    //That is it, assign the colour to the pixel.
    fragColor = vec4(colour,1.0);


}
