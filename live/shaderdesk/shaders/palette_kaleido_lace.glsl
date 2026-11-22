// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a color-changing pattern using a custom palette function with time-varying parameters.
vec3 pallete( float t ) {
    vec3 a = vec3 (0.368, 0.560, 0.560);
    vec3 b = vec3 (0.388, 0.265, 0.265);
    vec3 c = vec3 (-0.302, 1.433, -0.194);
    vec3 d = vec3 (0.397, -0.103, -0.052); 
    return a + b*cos( 6.28318*(c*t*d) );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ){
    vec2 uv = (fragCoord * 2.0 - iResolution.xy) / iResolution.y;    
    vec2 uv0 = uv;    
    vec3 finalColor = vec3(0.0);
    for (float i = 0.0; i < 4.0; i++) {
        uv = fract(uv * 1.9) - 0.5;    
        float d = length(uv) * exp(-length(uv0));
        vec3 col = pallete(length(uv0) + i*.4 + iTime*.4);
        d = sin(d*12. + iTime)/8.;
        d = abs(d);
        d = pow(0.02 / d, 1.1);
        finalColor += col * d;
    }
    fragColor = vec4(finalColor, 1.0);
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
