// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a 3D space with spherical and hyperbolic shapes using revolution equations.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.y - 0.5;
    uv.x -= 0.4;
    float col1 = 0.0+0.9*sqrt(1.0 - (sin(1.0+0.8*iTime)*3.0+6.5)*(uv.x*uv.x + uv.y*uv.y)); 
    float col2 = 2.0-1.0*sqrt(1.0 + (sin(3.0*iTime)+3.0)*(uv.x*uv.x + uv.y*uv.y)); 
    float col3 = 0.0+0.3*sqrt(-1.0 + (4.0*cos(iTime)+16.0)*(uv.x*uv.x + uv.y*uv.y)); 
    fragColor = vec4((0.5+0.5*sin(iTime))*col3,(0.5+0.5*cos(iTime))*col2,col1,1.0);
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
