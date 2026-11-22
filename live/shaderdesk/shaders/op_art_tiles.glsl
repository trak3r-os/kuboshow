// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a kaleidoscope light effect using cosine and sine functions to generate a swirling pattern of colors.
void mainImage_orig( out vec4 O, in vec2 U )
{
    O=vec4(0);
    vec3 u=vec3(2.*U-iResolution.xy,iResolution.y)*iTime/5e2;
    for(int i=0;i<2;i++){
        u=cos(u+iTime*.2)*2.;
        u+=sin(u-iTime*.2);
        O-=cos(3.*dot(u.xy,u.xy)+vec4(.3,.1,0,0));
    }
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
