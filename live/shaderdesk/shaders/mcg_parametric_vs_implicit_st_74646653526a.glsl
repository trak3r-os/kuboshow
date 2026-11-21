// Título: MCG: parametric vs implicit
// Autor: tale3d
// Copied from https://www.shadertoy.com/view/tdfSRj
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

    //Here we define our triangle. 
    // It has three vertices, two with fixed position and third depends on the mouse
    vec2 p2 = vec2(-0.6,0.5);
    vec2 p1 = mouse;

    //if the pixel we colouring is close enough to the point p1, we make it red
    //"close enough" means distance, which we calculate by using dot product of vector to itself
    //(see lecture on vectors)
    if (dot(c-p1, c-p1) < 0.001) colour = vec3(1.0,0.0,0.0);
    //the same is for second point, whose proximity we colour green
    if (dot(c-p2, c-p2) < 0.001) colour = vec3(0.0,1.0,0.0);

    //Direction for the line
    vec2 dp = p2-p1;
    
    //For parametric representation we can generate the point for the given value of t
    //As we are in the example that works for all the pixels, the idea of visualising that
    //   might be the following: make t time-dependent and visualise the point that
    //   corresponds to the value of t.
    //
    // Starting with time-dependent t: sin(iTime) iterates from -1 to 1
    //    0.5+0.5[-1,1] = [0,1], so actually t iterates between 0 and 1
    float t = 0.5+0.5*sin(iTime);
	
    //find the point given the value of t
    vec2 parametric = p1 + dp*t;

    //as previously, if the point is close enough to the given pixel, we colour it blue
    if (dot(c-parametric, c-parametric) < 0.001) colour = vec3(0.0,0.0,1.0);

    //now the implicit equation: we use one of the equations from the lecture
    float implicit = (c.x-p1.x)/dp.x - (c.y-p1.y)/dp.y;

    //if it is equal to 0, then we are on our straight line, but as we work with pixels 
    //   which might be slightly off, we use proximity test once again.
    if (abs(implicit) < 0.01) colour = vec3(0.0,0.0,0.0);     //Colour the line black.     
    
    //That is it, assign the colour to the pixel.
    fragColor = vec4(colour,1.0);


}
