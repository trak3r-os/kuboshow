// Título: Cross of Light 2
// Autor: GabrieleGiuseppini
// Copied from https://www.shadertoy.com/view/Wt2czz
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    float vertexProgress = mod(iTime, 1.0); // 0.0 -> 1.0
    // Map vertexProgress to -0.48 -> 1.48
    float progress = -0.48 + vertexProgress/(2. * .48);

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
    
    progress = pow(1. - abs(progress), 9.0);
    
    float alpha = 1.0 - smoothstep(0.0, progress, sqrt(abs(rotNdc.x * rotNdc.y)));

    fragColor = vec4(alpha, alpha, alpha, 1.0);
}
