// Título: Colorful donut
// Autor: renansales
// Copied from https://www.shadertoy.com/view/fsVXzR
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = (fragCoord/iResolution.xy -0.5)*2.0;
    
    float aspectRatio = iResolution.x/iResolution.y;
    uv.x *= aspectRatio;
    
    fragColor.rg = uv;
    fragColor.b = 1.0;
    
    float thickness = iMouse.x/iResolution.x;
    float fade = 0.005;
    thickness += fade;
    float wfreq = 50.0;
    float distance = 1.0 - length(uv);//sin(wfreq*length(uv));
    vec3 col = vec3(smoothstep(0.0,fade,distance));
    
    //fragColor.rgb = vec3(distance);
    //fragColor.rgb = vec3(1.0,0.50,0.4);
    col*= vec3(smoothstep(thickness,thickness-fade,distance));
    
   
    
    fragColor.rgb = col;
    fragColor.rgb *= cos(iMouse.x/iResolution.x+iTime+uv.xyx+vec3(0,2,4));//
    
}
