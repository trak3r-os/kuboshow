// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates an abstract artwork using zzart.3d2k.com, with evolving colors and patterns based on time and screen resolution.
void mainImage_orig(out vec4 a, vec2 p) {
    vec2 q=p/iResolution.xy;\
    a=vec4(2.28*q-4.3,3.53*q-7.67);\
    a=cos(a.yywx*a.yyxz+iTime*1.57);\
    a-=exp2(a.wyxy);\
    vec4 b=(a.wyzy+a.yyzw)*sign(a.y);\
    a/=vec2(.88,.42).yyxy;\
    a/=a.xzxx;\
    a+=b.zzww-normalize(b.yxyw)-log2(b.wwxx);\
    b=clamp(abs(mod(3.71-.9*a.x+vec4(0,4,2,1),6.)-3.)-1.,0.,1.);\
    a=a.z*mix(vec4(1),b*b*(3.-2.*b),a.y/8.);}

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
