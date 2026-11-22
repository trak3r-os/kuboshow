// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that implements a scrolling Truchet tiling pattern using hash functions and smoothstep noise.
float Hash21(in vec2 id) {
    vec2 n = id * fract(dot(id, vec2(534.75, 65.54)));
    return fract(dot(id + n, n));
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = ((fragCoord - 0.5 * iResolution.xy) / iResolution.y) * 10.0 + iTime;
    vec2 cellLocation = floor(uv);
    vec2 cellLocalUV = fract(uv) - 0.5;
    cellLocalUV.x *= Hash21(cellLocation) < 0.5 ? -1.0 : 1.0;
    vec2 circleUV = cellLocalUV - (cellLocalUV.x + cellLocalUV.y < 0.0 ? -1.0 : 1.0) * 0.5;
    float circleDist = length(circleUV) - 0.5;
    vec3 color = vec3(smoothstep(0.3, 0.0, abs(circleDist)));
    fragColor = vec4(color, 1.0);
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
