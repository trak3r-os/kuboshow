// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a palette-based design using a cosine function and iterative calculations with time.
vec3 palette( float t ) {
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263,0.416,0.557);
    return a + b*cos( 6.28318*(c*t+d) );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 uv = (fragCoord / iResolution.xy * 2.0 -1.0) ;
    uv.x *= iResolution.x / iResolution.y ;
    vec2 uv_0 = uv;
    vec3 _black = vec3(0.0); 
    for(float i = 0.0; i< 3.0;i++){
         uv *= 2.0 ; 
        uv = fract(uv);
        uv -= 0.5 ; 
        float _d  = length(uv) * exp(-length(uv_0));
        vec3 _col = palette(length(uv_0) + i*0.4 +  iTime*0.4);
        _d = sin(_d*8. + iTime)/8. ;
        _d = abs(_d);
        _d = pow(0.01/_d , 1.2) ;
        _col *= _d;
        _black += _col;
    }
    fragColor = vec4(_black,1.0);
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
