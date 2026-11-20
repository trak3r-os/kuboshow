// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Bandpow
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a tunnel-like effect with time-varying colors and warped geometry.
#define ITER cos(iTime * 0.3) * 15.
#define BANDPOW (4. * (0.2 + 1.6 * mando1))
mat2 r2d (float a) {
    float c = cos(a); float s = sin(a);
    return mat2(c,s,-s,c);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord /iResolution.xy - 0.5;
    uv.x *= iResolution.x / iResolution.y;
    uv.xy = r2d(iTime * 0.4) * atan(uv.xy);
    uv.xy *= length(sin(1.) / length(0.4*iTime) + mod(length(abs(uv) - sin(iTime * 1.)) - 0.15, 2.));
    uv.y = sin(atan(uv.y, uv.x) * floor(ITER)) * BANDPOW;
    vec3 col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));
    fragColor = vec4(col,1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
