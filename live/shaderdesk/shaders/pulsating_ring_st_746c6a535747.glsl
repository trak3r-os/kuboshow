// Título: pulsating ring
// Autor: raistm
// Copied from https://www.shadertoy.com/view/tljSWG
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1, based on the width)
    vec2 uv = fragCoord/iResolution.x;
    vec2 mUv = iMouse.xy/iResolution.x;
    float flash = (sin(iTime*9.0) + 1.0) / 2.0;
    float colorFactor = mix(0.5, 1.0, flash);
    
    float thickness = 0.01;
    float radius = 0.1;
    float gradientThickness = 0.02;
    
    float dist = distance(uv, mUv);
    float col1 = smoothstep(radius, radius + gradientThickness, dist);
    float col2 = smoothstep(radius + gradientThickness + thickness, radius + (2.0f * gradientThickness) + thickness, dist);
    float col = (col1 - col2) * colorFactor;

    // Output to screen
    fragColor = vec4(col, 0.0, 0.0, 1.0);
}
