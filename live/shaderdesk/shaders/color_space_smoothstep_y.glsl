// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that approximates the minimum and maximum values of a color space using smoothstep function and applies it to the image with yellow for pseudo-min and green for pseudo-max
#define S(v)  smoothstep(2./R.y,0., v)
void mainImage_orig( out vec4 O, vec2 U )
{
    vec2 R = iResolution.xy;
    U /= R;
    float p = 15.,
         x1 = U.x, x2 = U.x + iTime/6.,
#if 0
         v0 = .5+.5*cos(6.28*x1),
         v1 = .5+.5*cos(6.28*x2),
#else
         v0 = .5+.3*cos(6.28*x1)     + .2*sin(6.28*x1*2.7),
         v1 = .5+.2*cos(6.28*x2*1.3) - .3*sin(6.28*x2*3.1),
#endif
          m = pow( pow(v0,-p) + pow(v1,-p), -1./p),
          M = pow( pow(v0, p) + pow(v1, p),  1./p);
    O = S( U.y- vec4(m,M,0,0) );
    O = mix( O, vec4(1,0,0,0), S( abs(U.y-v0) ) );
    O = mix( O, vec4(1,0,0,0), S( abs(U.y-v1) ) );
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
