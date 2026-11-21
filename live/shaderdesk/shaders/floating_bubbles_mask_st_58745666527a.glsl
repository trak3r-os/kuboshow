// Título: floating bubbles mask
// Autor: perebalsach
// Copied from https://www.shadertoy.com/view/XtVfRz
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float noise1(vec2 p)
{
    p = fract(p * vec2(233.42, 865.32));
    p += dot(p, p+32.33);
    return fract(p.x * p.y);
}

vec2 noise2(vec2 p)
{
    float n = noise1(p);
    return vec2(n, noise1(p+n));
}

vec2 getPos(vec2 id)
{
    vec2 noise = noise2(id);
    
    float x = sin(iTime * noise.x);
    float y = cos(iTime * noise.y);
    
    return vec2(x, y) * 0.4;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = (fragCoord - .5 * iResolution.xy) /iResolution.y;

    // Time varying pixel color
   
    vec3 col = vec3(.0);
    uv *= 5.0;
    float m = .0;
    
    vec2 gridUv = fract(uv) -.5;
    vec2 cellId = floor(uv);
    
    vec2 p = getPos(cellId);
    float d = length(gridUv - p);
    m = smoothstep(.1, .05, d);
        
    col = vec3(m);
    
    // Grid debug
    // col.rg = gridUv;
    
    // Output to screen
    fragColor = vec4(col,1.0);
    
}
