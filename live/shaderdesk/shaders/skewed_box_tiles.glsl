// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a distorted image using skew and modulo operations with a box function
float box(vec2 s, vec2 b) {
    vec2 q = abs(s) - b;
    float inside = min(max(q.x, q.y), 0.0);
    float outside = length(max(q, 0.0));
    return inside + outside;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (2.0 * fragCoord - iResolution.xy)/iResolution.y;
    vec2 p = uv - vec2(iTime * 0.25);
    vec2 modulo = vec2(0.5);
    vec2 halfModulo = modulo * 0.5;
    p = mod(p + halfModulo, modulo) - halfModulo;
    float skew = sin(iTime) * 0.5;
    p *= mat2(
        1, -sin(skew),
        -sin(skew), 1
    );
    float d = box(p, vec2(0.1));
    vec3 col = vec3(-sign(d));
    fragColor = vec4(col,1.0);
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
