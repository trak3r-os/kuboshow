// Título: Cross of Light
// Autor: GabrieleGiuseppini
// Copied from https://www.shadertoy.com/view/XlVBWW
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    float progress = mod(iTime, 1.0) - 0.5; // (-0.5, 0.5]

    // Calculate fragment's coordinates in the NDC space
    vec2 centeredFragCoord = fragCoord.xy - iResolution.xy / 2.0;
    vec2 ndc = vec2(
        centeredFragCoord.x / iResolution.x,
        centeredFragCoord.y / iResolution.y) * 2.0;

    vec2 centerPosition = iMouse.xy - iResolution.xy / 2.0;
    vec2 centerNdc = vec2(
        centerPosition.x / iResolution.x,
        centerPosition.y / iResolution.y) * 2.0;
    
    // Center
    ndc = vec2(ndc.x - centerNdc.x, centerNdc.y - ndc.y);

    // ------------------    
    
    vec2 rotNdc = ndc;
    
    progress = pow(abs(progress), 3.0);
        
    // Calculate tapering along each arm
    float taperX = pow(100000.0 * abs(rotNdc.x), 1.6) * progress;
    float taperY = pow(100000.0 * abs(rotNdc.y), 1.6) * progress;
    
    // Calculate width along arm
    float sx = max(0.0, (1.0-rotNdc.x * rotNdc.x * taperY));
    float sy = max(0.0, (1.0-rotNdc.y * rotNdc.y * taperX));
    float alpha = (sx + sy) / 2.0;

    fragColor = vec4(alpha, alpha, alpha, 1.0);
}
