// Título: hjyShaderTest01
// Autor: hongjeongyun
// Copied from https://www.shadertoy.com/view/4sVXWw
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
	
    float aspectRatio = iResolution.x / iResolution.y; // ë¹„ìœ¨ ê³„ì‚°ê°’
    
    uv -= vec2(0.5,0.5); // ì›ì ì„ ì¤‘ì•™ìœ¼ë¡œ
    uv.x *= aspectRatio; // ë¹„ìœ¨ì„¤ì •
    
    
    float L = length(uv);
    
    float theta = atan(uv.y, uv.x);
    
    vec3 color;
    
    float r = 0.5 + 0.1 * sin(iTime);
    
    //float r = 0.5 + 0.1 * cos(iTime) * sin((theta * iTime) * 8.0);
    
    if(L > r)
    {
        color = vec3(1.0,0.0,0.0);
    }
    else
    {
        color = vec3(0.0,1.0,0.0);
    }
    
    fragColor = vec4(color,1.0);
    
    //fragColor = vec4(uv,0.5+0.5*sin(iTime),1.0);
}
