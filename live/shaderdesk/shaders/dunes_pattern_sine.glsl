// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a pattern resembling dunes using sine functions and other calculations
float divisionD(vec2 uv, vec2 pos) {
    float d = 0.0;
    d = sin(iTime + uv.y * uv.x) * (uv.x - pos.x) - uv.y + pos.y;
    float fase = mod(iTime, 6.283);
    d = step(0.8, d);
    return d;
}
float pointD(vec2 uv, vec2 pos) {
    float d = length(uv - pos);
    d = step(0.05, d);
    d = 0.00001 / d;
    return d;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord / iResolution.xy * 2.0 - 1.0;
    uv.x *= iResolution.x / iResolution.y;
    vec3 finCol = vec3(0.0);
    vec3 divCol = vec3(0.7, 0.3, 0.0);
    vec3 pointCol = vec3(0.0, 1.0, 1.0);
    vec2 points[4] = vec2[4](vec2(sin(iTime), cos(iTime)), vec2(cos(iTime), 0.5), vec2(0.8, sin(iTime * 0.1)), vec2(cos(iTime)));
    for (int i = 0; i < points.length(); i++) {
        finCol += divisionD(uv, points[i]) * divCol;
    }
    fragColor = vec4(finCol, 1.0);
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
