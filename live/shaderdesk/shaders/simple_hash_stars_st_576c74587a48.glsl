// Título: Simple hash stars
// Autor: rabbitator
// Copied from https://www.shadertoy.com/view/WltXzH
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k



float hash1( uint n ) 
{
    // integer hash copied from Hugo Elias
	n = (n << 13U) ^ n;
    n = n * (n * n * 15731U + 789221U) + 1376312589U;
    return float( n & uvec3(0x7fffffffU))/float(0x7fffffff);
}


void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    uvec2 p = uvec2(fragCoord);
    
    float c = vec3( hash1(p.x + 1920U*p.y - uint(iMouse.x) + (1920U*1080U))).z;
    
    c = pow(c, (sin(iTime*0.5)+1.2) * 1000.0);
    
	fragColor = vec4(vec3(c),1.0);
}
