// Título: 2D Rounded Rectangle
// Autor: amine_sebastian
// Copied from https://www.shadertoy.com/view/WtdSDs
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// from http://www.iquilezles.org/www/articles/distfunctions/distfunctions.htm
float roundedBoxSDF(vec2 CenterPosition, vec2 Size, float Radius) {
    return length(max(abs(CenterPosition)-Size+Radius,0.0))-Radius;
}
void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
    // The pixel space scale of the rectangle.
    vec2 size = vec2(300.0f, 300.0f);
    
    // the pixel space location of the rectangle.
    vec2 location = iMouse.xy;

    // How soft the edges should be (in pixels). Higher values could be used to simulate a drop shadow.
    float edgeSoftness  = 1.0f;
    
    // The radius of the corners (in pixels).
    float radius = (sin(iTime) + 1.0f) * 30.0f;
    
    // Calculate distance to edge.   
    float distance 		= roundedBoxSDF(fragCoord.xy - location - (size/2.0f), size / 2.0f, radius);
    
    // Smooth the result (free antialiasing).
    float smoothedAlpha =  1.0f-smoothstep(0.0f, edgeSoftness * 2.0f,distance);
    
    // Return the resultant shape.
    vec4 quadColor		= mix(vec4(1.0f, 1.0f, 1.0f, 1.0f), vec4(0.0f, 0.2f, 1.0f, smoothedAlpha), smoothedAlpha);
    
    // Apply a drop shadow effect.
    float shadowSoftness = 30.0f;
    vec2 shadowOffset 	 = vec2(0.0f, 10.0f);
    float shadowDistance = roundedBoxSDF(fragCoord.xy - location + shadowOffset - (size/2.0f), size / 2.0f, radius);
    float shadowAlpha 	 = 1.0f-smoothstep(-shadowSoftness, shadowSoftness, shadowDistance);
    vec4 shadowColor 	 = vec4(0.4f, 0.4f, 0.4f, 1.0f);
    fragColor 			 = mix(quadColor, shadowColor, shadowAlpha - smoothedAlpha);
}
