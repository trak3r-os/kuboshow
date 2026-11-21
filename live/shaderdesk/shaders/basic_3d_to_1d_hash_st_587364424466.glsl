// Título: Basic 3D-to-1D Hash
// Autor: TEttinger
// Copied from https://www.shadertoy.com/view/XsdBDf
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

// CC0 license, do what thou wilt

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec3 uv = mod((vec3((fragCoord.xy / iResolution.xy), iTime) * 11035.15245)
                  // these are based off a number I had good results with as an increment with
                  // 64-bit integer CPU hashing, 0x369DEA0F31A53F85, and its powers modulo 64 bits
                  + vec3(393555.9000370003845, -55865.4634555294951, 782941.5577042901757),
                  96.9875);
    float h = fract(dot(uv + uv.yzx + uv.zxy, fract(uv * uv)));
// to generate grayscale:
    fragColor = vec4(h, h, h, 1.0);
// to generate color:
//    float r = h;
//    float g = fract(h * 78294.15577042901757);
//    float b = fract(h * 258.654634555294951);
//    fragColor = vec4(r, g, b, 1.0);
}

// below has occasional pure-black frames when any component of uv is 0.0 .
//    float h = fract(dot((uv * uv.yzx * uv.zxy), fract(uv * uv)));
