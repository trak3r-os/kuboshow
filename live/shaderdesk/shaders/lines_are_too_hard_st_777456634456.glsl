// Título: lines are too hard
// Autor: aliser
// Copied from https://www.shadertoy.com/view/wtVcDV
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float calculateSlope(vec2 fromXY, vec2 toXY) {
    return (toXY.y - fromXY.y) / (toXY.x - fromXY.x);
}

float calculateTheB(vec2 tipPnt, float slope) {
    return tipPnt.y - slope * tipPnt.x;
}

float calculateYforX(float slope, float x, float b) {
    return slope * x + b;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 lineSegmentFromXY = vec2(128.0, 256.0);
    vec2 lineSegmentToXY = iMouse.xy;
    float tolerance = 5.0;
    
    float slope = calculateSlope(lineSegmentFromXY, lineSegmentToXY);
    float b = calculateTheB(lineSegmentFromXY, slope);
    float targetY = calculateYforX(slope, fragCoord.x, b);
    
    bool withinLine = abs(targetY - fragCoord.y) <= tolerance;
    bool withinHorizontalBound = fragCoord.x >= min(lineSegmentFromXY.x, lineSegmentToXY.x) && 
                                 fragCoord.x <= max(lineSegmentFromXY.x, lineSegmentToXY.x);
    bool withinVerticalBound = fragCoord.y >= min(lineSegmentFromXY.y, lineSegmentToXY.y) && 
                               fragCoord.y <= max(lineSegmentFromXY.y, lineSegmentToXY.y);
    bool shouldDraw = withinLine && withinHorizontalBound && withinVerticalBound;
    vec3 col = vec3(1., 1., 1.);
    if(shouldDraw) {
        // Normalized pixel coordinates (from 0 to 1)
        vec2 uv = fragCoord/iResolution.xy;

        // Time varying pixel color
        col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));   
    }
    // Output to screen
    fragColor = vec4(col,1.0);
}
