// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a gradient of the signed distance function for a visualization of the SDF surface.
float sdFunc(vec2 fragPos)
{
    #ifdef SD_POINT
    return length(point * iResolution.xy - fragPos) - (80. + 40.*sin(iTime*0.5));
    #endif
    float sdf_angle = 1. + iTime / 2.;
    fragPos -= vec2(0.5, 0.5) * iResolution.xy;
    fragPos *= mat2(cos(sdf_angle),-sin(sdf_angle),sin(sdf_angle),cos(sdf_angle));
    fragPos -= vec2(0.0, -0.2) * iResolution.xy;
    vec2 d = abs(fragPos) - vec2(110.,20.);
    float rect = min(max(d.x,d.y),0.0) + length(max(d,0.0));
    vec2 d2 = abs(fragPos) - vec2(20.,110.);
    float rect2 = min(max(d2.x,d2.y),0.0) + length(max(d2,0.0));
    float circle = distance(fragPos, vec2(150., 150.)) - 60.;
    circle = min(circle, distance(fragPos, vec2(-150, 150.)) - 120.);
 	return min(min(rect, circle), rect2);
}
vec4 colorFunc( vec2 fragCoord )
{
    vec4 color;
    float sd = sdFunc(fragCoord);
    float eps = 0.1;
    vec2 normal = vec2(sd - sdFunc(fragCoord - vec2(eps, 0)), sd - sdFunc(fragCoord - vec2(0, eps)));
    normal = normalize(normal);
    vec2 grad = normal;
    #ifdef vis0
    color = vec4(1,1,1,1);
    if(sd < 0.)
    {
        color = vec4(0.4,0.4,1,1);
    }
    return color;
    #endif
    #ifdef vis1
    color = vec4( abs(sd / max(iResolution.x, iResolution.y))*10. );
    if(sd < 0.)
    color = vec4(color.r, 0, 0, 1);
    return color;
    #endif
    if(iMouse.z > 0.)
    {
        color = vec4( fract(sd / max(iResolution.x, iResolution.y) * 20.) );
    }
    else
    {
        color = vec4(grad,0,1);
    }
    if(sd < 0.)
    {
        color = vec4(0.4,0.4,1,1);
    }
    return color;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    fragColor = colorFunc(fragCoord);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
