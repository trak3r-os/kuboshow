// Título: Spiral .
// Autor: ChuckNorris
// Copied from https://www.shadertoy.com/view/XsjSDh
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

// LICENSE: CC0
// *-SA-NC considered to be cancerous and non-free

const float PI = 3.14159;

void mainImage( out vec4 fragColor, in vec2 fragCoord ){
    vec2 uv = fragCoord.xy / iResolution.xy * 2.0 - 1.0;
    uv.x *= iResolution.x/iResolution.y;
    
    float r = length(uv);
    float a = atan(uv.y, uv.x)*10.0;
    a += iTime*10.0;
    a += log(r)*50.0;
    
    float g = cos(mod(a, PI)*2.0)*0.5 + 0.5;
    
    g *= smoothstep(0.0, 0.7, r);
    
    fragColor = vec4(g);
}
