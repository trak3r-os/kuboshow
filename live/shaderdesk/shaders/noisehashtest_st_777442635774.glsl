// Título: NoiseHashTest
// Autor: Mario8664
// Copied from https://www.shadertoy.com/view/wtBcWt
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float hash(float x)
{
    x = 123.0 * fract(x * 67.0 + 0.1276795);
    return fract(x*x);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    
    float factor = 0.002;
    float scrollSpeed = 0.08;
    float yOffset = 0.5;
    float yScale = 0.5;
    float xScale = 1.0;
    float xPrecision = 500.0;
    float fps = 60.0;
    
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;

    float inputTime = floor(iTime * fps) / fps * scrollSpeed;
    // Time varying pixel color
    float noise = hash( floor((uv.x * xScale + inputTime) * xPrecision) / xPrecision);
    vec3 col = (abs(uv.y - yOffset * yScale - noise * yScale) <= factor) 
        && uv.x >= 0.0 ? vec3(noise, 0.2, 0.2) : vec3(0.8,1.0,uv.y);
    
    col = (abs(uv.y - yOffset * yScale + 0.2 * yScale) <= 0.005) && uv.x >= 0.0 ? vec3(noise, noise, noise) : col; 
    
    // Output to screen
    fragColor = vec4(col,1.0);
}
