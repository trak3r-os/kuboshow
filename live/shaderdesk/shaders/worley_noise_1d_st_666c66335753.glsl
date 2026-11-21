// Título: Worley noise 1D __
// Autor: Envy24
// Copied from https://www.shadertoy.com/view/flf3WS
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

/*  
    Returns hash in range [0.0; 1.0].
*/
float sample1DHashUI32(uint value)
{
    // Pick some enthropy source values.
    // Try different values.
    const uint enthropy0 = 12345u;
    const uint enthropy1 = 67890u;

    // Calculate hash.
	value += enthropy1;
	value *= 445593459u;
	value ^= enthropy0;

    // 1.0f / 4294967295.0f = 2.32830644e-10
    
    return float(value * value * value) * 2.32830644e-10;
}

float WorleyNoise1D(float u)
{
    // Fractial part.
    float fractU = u - floor(u);

    // Integer part.
    u = floor(u);

    float minDistance = 3.40282347e+37f; // FL_MAX = 3.40282347e+38f

    for (float y = -1.0f; y < 2.0f; y += 1.0f)
    {
        for (float x = -1.0f; x < 2.0f; x += 1.0f)
        {
            // Pseudorandom sample coordinates in corresponding cell.
            float xSample = x + sample1DHashUI32(uint(u + x));

            // Distance from pixel to pseudorandom sample.
            //float _distance = 
                //sqrt((fractU - xSample) * (fractU - xSample));
                
            float _distance = 
                (fractU - xSample) * (fractU - xSample);

            // Mistance from pixel to pseudorandom sample.
            minDistance = min(minDistance, _distance);
        }
    }

    return minDistance;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy * 6.0f;
    
    float _u = uv.x + iMouse.x * 0.1f + iTime * 0.1f;

    float gray = WorleyNoise1D(_u) * 0.5f;
    gray += WorleyNoise1D(_u * 2.054f) * 0.25f;
    gray += WorleyNoise1D(_u * 4.554f) * 0.125f;
      
    // Notscalable anti-aliasing.
    //gray = smoothstep(0.0f, 1.0f, abs((uv.y - 2.5f) - gray) * 100.0f);
    
    // Scalable anti-aliasing (from FabriceNeyret2 advice).
    float lineWidth = 16.0/iResolution.y;
    gray = smoothstep(0.0, lineWidth, abs((uv.y - 2.5) - gray));
    
    // No anti-aliasing
    //gray = 1.0f - float(abs(uv.y - gray) < 0.003f);

    // Output to screen
    fragColor = vec4(vec3(gray),1.0);
}
