// Título: The simplest 3D TheArtOfCode
// Autor: stradiotto
// Copied from https://www.shadertoy.com/view/3tfyRr
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

/*
1) This is the example from Youtube - ShaderToy Tutorial - The simplest 3D
https://www.youtube.com/watch?v=dKA5ZVALOhs&list=PLGmrMu-IwbguU_nY2egTFmlg691DN7uE5&index=11

2) To make the point fixed in space, in the code, 
uncomment the first definition of vec3 p, 
and comment the second definition of vec3 p

3) To just make the normal circular movement of vec3 p,
comment line (2) and uncomment line (3)

4) To remove the blurring effect from the point, uncomment line (4)

*/

float DistLine(vec3 ro, vec3 rd, vec3 p)
{
    return length(cross(p-ro, rd)) / length(rd);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;    
    uv -= .5;
    uv.x *= iResolution.x / iResolution.y;
    
    vec3 ro = vec3(0., 0., -1.);
    vec3 rd = vec3(uv.x, uv.y, 0.) - ro;
    
    
    //vec3  p = vec3(0., 0., 3.); //(1)
    vec3  p = vec3(
        4.* sin(iTime), 
        1.* sin(4. * iTime) + .3 * cos(8.5 * iTime), //(2)
        //0., //(3)
        8. + 4.* cos(iTime)
    );
    
	float d = DistLine(ro, rd, p);
    
    d = smoothstep(.1, .09, d); //(4)
    
    fragColor = vec4(d);
}
