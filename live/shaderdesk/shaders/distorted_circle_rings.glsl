// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a circle pattern with varying colors and distortion, using smoothstep and noise functions.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ){
    vec2 uv = (fragCoord * 2. - iResolution.xy) / iResolution.y; 
    vec2 uv0 = uv; 
    vec3 finalColor = vec3(uv.x, uv.y, 0.); 
    float circle = 2.1*length(finalColor);
    for (float i = 10.2; i < 11.1; i++){
        circle = 1.2*sin(pow(smoothstep(pow(fract(circle * i / 2.1), 2.2), 1.5, .65*circle), 1.) + .9 * iTime); 
        fragColor = .2 * vec4(.2 * i * circle + sin(iTime *.1), .4 * i * circle, i/20. * circle, 1.0); 
        vec3 distortion = .3 * (vec3(uv * 1.2, iTime * 0.2));
        fragColor = vec4(fragColor.xyz + 2.*distortion.x + 2.*distortion.y, 1.0);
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
