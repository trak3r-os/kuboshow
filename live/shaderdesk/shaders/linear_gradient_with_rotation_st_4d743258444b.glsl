// Título: Linear Gradient with Rotation
// Autor: smack0007
// Copied from https://www.shadertoy.com/view/Mt2XDK
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{   
    vec4 startColor = vec4(1.0, 0.0, 0.0, 1.0);
    vec4 endColor = vec4(1.0, 1.0, 0.0, 1.0);
    float currentAngle = -(iTime * 36.0);
    
    vec2 uv = fragCoord.xy / iResolution.xy;
    
    vec2 origin = vec2(0.5, 0.5);
    uv -= origin;
    
    float angle = radians(90.0) - radians(currentAngle) + atan(uv.y, uv.x);

    float len = length(uv);
    uv = vec2(cos(angle) * len, sin(angle) * len) + origin;
	    
    fragColor = mix(startColor, endColor, smoothstep(0.0, 1.0, uv.x));
}
