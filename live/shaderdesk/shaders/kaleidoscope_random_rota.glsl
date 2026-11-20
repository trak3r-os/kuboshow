// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a kaleidoscope effect with randomized rotations and color variations.
float random(vec2 uv) {
    return fract(sin(dot(uv, vec2(13.1251, 824.1231))) * 1000000.0);
}
vec2 rot2d(vec2 uv, float deg) {
    return vec2(cos(deg) * uv.x - sin(deg) * uv.y, sin(deg) * uv.x + cos(deg) * uv.y);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = -1.0 + 2.0 * fragCoord / iResolution.xy;
	float aspect = iResolution.x / iResolution.y;
    uv.x *= aspect;
    uv = rot2d(uv, iTime * 0.3);
    for (int i = 0; i < 10; i++) {
        uv = abs(uv) - 0.15;
        uv = rot2d(uv, iTime * 0.3);
    }
    float l = length(uv);
    if (l < (sin(iTime * 0.3) * 0.5 + 0.5) * 0.1 + 0.05) {
        l = 1.0;
    }
    fragColor = vec4(l, l, 0.5, 1.0);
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
