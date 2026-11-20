// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a procedural texture inspired by topographical maps using fractal and sine functions.
float stepper(float x) {
    return fract(x*50.0);
}
float bounce(float x) {
    return 2.0 * abs(x -0.5);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float aspect = iResolution.y /iResolution.x;
    vec2 uv = fragCoord/iResolution.xy;
    uv -= vec2(0.5,0.5);
    uv.y *= aspect;
    vec2 c1 = vec2(0.3 * sin(iTime * 0.25),
                   0.2 * cos(iTime * 0.75));
    vec2 c2 = vec2(0.4 * sin(iTime * 1.00),
                   -0.2 +0.1 * cos(iTime * 0.25));
    vec2 c4 = vec2(0.1 + 0.5 * sin(iTime * 0.75),
                   0.3 * cos(iTime * 1.00));
    vec2 middle = vec2(0.0,0.0);
    float d1 = length(c1-uv);
    float d2 = length(c2-uv);
    float d4 = length(c4-uv);
    float tdist = 0.7 * (d1 + d2 + d4- length(vec3(d1, d2, d4)));
    float level = bounce(stepper(pow(tdist, 0.125)));
    fragColor = vec4(level,level,level, 1.0);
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
