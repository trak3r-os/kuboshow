// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that visualizes distance fields using a fractal function with sharp contrast and resistance to zooming and optical illusions of transparency overlay.
#define frame(u) (u-.5*iResolution.xy)/iResolution.y
void mainImage_orig(out vec4 O,in vec2 U){vec2 u=frame(U);
 float zoom=(sin(iTime*.2)*.5+.6)*99.;
 u*=zoom;
 vec2 m=frame(iMouse.xy)*zoom-u;
 float d=log(length(m*9.));
 float a=sin(iTime)*.25+.75;
 d=fract(.25-(fract(d)-.5)*a);
 u=fract(u);
 u.x*=.5;
 O=vec4(d,u,1.);}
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
