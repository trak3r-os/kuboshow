// Título: Circle Drawing
// Autor: Thejokemachine
// Copied from https://www.shadertoy.com/view/lssfzr
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    vec2 mPos = iMouse.xy / iResolution.xy;
    
    
    float thickness = .01f;
    float radius = 0.1f;
    vec4 backgroundColor = vec4(1,1,1,1);
    vec4 circleColor = vec4(0,0,0,1);
    
	fragColor = backgroundColor;
    vec2 d = uv - mPos;
    d.x *= 1.78f;
    float distance = (d.x * d.x + d.y * d.y);
    
    if (distance >= radius - thickness / 2.f && distance <= radius + thickness / 2.f)
    {
        float angle = abs(degrees(atan(d.y, d.x)));
        angle *= sin(iTime);
        fragColor = circleColor;
        fragColor.r = .5f-(angle / 180.f);
        fragColor.g = 1.f-(angle / 180.f);
        fragColor.b = angle / 180.f;
    }
}
