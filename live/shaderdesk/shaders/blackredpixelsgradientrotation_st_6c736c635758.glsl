// Título: BlackRedPixelsGradientRotation
// Autor: nikitazu
// Copied from https://www.shadertoy.com/view/lslcWX
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float median( float x )
{
    return 2.0 * x;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    float rotation = sin(iTime);
    
    vec2 relativePoint = fragCoord.xy / iResolution.xy;
    
    float kx = rotation;
    float ky = 1.0 - kx;
    
    float redness = relativePoint.x * kx + relativePoint.y * ky;
    float greenness = 1.0 - redness;
    
    fragColor = vec4(
        median(redness)
      , median(greenness)
      , 0.0
      , 1.0
    );
}
