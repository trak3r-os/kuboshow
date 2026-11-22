// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a spiral pattern with a square wave direction using a combination of sine and cosine functions, resulting in a smoother image with antialiasing.
#define r(a) mat2(cos(a),-sin(a),sin(a),cos(a))
void mainImage_orig( out vec4 O, vec2 u )
{
    vec2 R = iResolution.xy,
	     U = r(iTime) * ( u+u - R ) / R.y,
         S = sign(U) * r(.1);  
    O = vec4( sin( 8.* log( dot( U, S ) ) + atan(S.y,S.x) -10.*iTime) );
	O = smoothstep( .7, .5, abs(O) );                                       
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
