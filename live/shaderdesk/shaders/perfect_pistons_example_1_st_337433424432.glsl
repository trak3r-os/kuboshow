// Título: Perfect Pistons Example 1
// Autor: blackle
// Copied from https://www.shadertoy.com/view/3t3BD2
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

//CC0 1.0 Universal https://creativecommons.org/publicdomain/zero/1.0/
//To the extent possible under law, Blackle Mori has waived all copyright and related or neighboring rights to this work.

float piston(vec2 p, float width, float height) {
    p.x = abs(p.x) - width;
    p.y -= height;
    return length(max(p,0.0)) + min(0.0, max(p.x,p.y));
}

float scene(vec2 p) {
    float center = floor(p.x) + 0.5;
    float neighbour = center + ((p.x < center) ? -1.0 : 1.0);

    float width = 0.3;
    float height = sin(iTime + center)*2.;
    float me = piston(p - vec2(center, 0), width, height);
    float next = piston(p - vec2(neighbour, 0), width, 2.0);
    return min(me, next);
}

vec3 shadeDistance(float d) {
    float dist = d*100.0;
    float banding = max(sin(dist), 0.0);
    float strength = sqrt(1.-exp(-abs(d)*2.));
    float pattern = mix(strength, banding, (0.6-abs(strength-0.5))*0.3);
    
    vec3 color = vec3(pattern);
    
    color *= d > 0.0 ? vec3(1.0,0.56,0.4) : vec3(0.4,0.9,1.0);

    return color;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = (fragCoord-0.5*iResolution.xy)/iResolution.y;
    vec2 mouse = (iMouse.xy-0.5*iResolution.xy)/iResolution.y;
    uv*=5.;
    mouse*=5.;

    float mousedist = scene(mouse);
    vec3 col = shadeDistance(scene(uv));
    if (distance(mouse, uv) < abs(mousedist) && iMouse.z > 0.) col *=0.5;

    fragColor = vec4(col,1.0);
}
