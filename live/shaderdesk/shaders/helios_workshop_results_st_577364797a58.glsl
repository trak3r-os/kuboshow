// Título: Helios - Workshop Results
// Autor: BackwardsCap
// Copied from https://www.shadertoy.com/view/WsdyzX
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define size 7.
#define SS(U) smoothstep((size*1.5)/iResolution.y,0.,U)

float hash21(vec2 p)
{
    return fract(sin(dot(p.xy,vec2(1879.13287,5712.1273)))*12893.1278);
}

float circle(vec2 p, float r)
{
    return SS(length(p)-r);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    
    uv-=.5;
    
    uv.x *= iResolution.x/iResolution.y;
    
    uv *= size;
        
    float id = hash21(floor(uv));
    
    uv = fract(uv)-.5;

    //red circle
    vec2 pos = uv - vec2(sin(iTime*2.*id),cos(iTime-id*100.))/3.;
    float c = circle(pos, .1);
    
    //green circle
    vec2 pos2 = uv - vec2(sin(iTime-id*50.),cos(iTime*id))/3.;
    float c2 = circle(pos2, .1);
    
    //blue circle
    vec2 pos3 = uv - vec2(sin(iTime-id*20.),cos(iTime/2.-id))/3.;
    float c3 = circle(pos3, .1);
    
    
    //add our colors together
    vec3 col = vec3(c,c2,c3);
    
    // Output to screen
    fragColor = vec4(col,1.0);
}
