// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a static pattern of interconnected circles created by the intersection of two offset arrays of circles.
float sdfCircle(vec2 uv, float r, vec2 offset) {
    return length(uv) - r;
}
float oprepLim(vec2 p, float r, float c, vec2 l) {
    vec2 q = p-c*clamp(round(p/c),-l,l);
    return sdfCircle(q, r, vec2(.0));
}
vec3 drawScene(vec2 uv) {
    vec3 col = vec3(0, 0, 1);
    vec3 shapeCol = vec3(1, 0, 0);
    float circle = sdfCircle(uv, 0.1, vec2(0));
    float res; 
    float eps = 2.0 / iResolution.y;
    float cArray1;
    cArray1 = oprepLim(uv, 0.1, 0.2, vec2(4, 2));
    cArray1 = smoothstep(-eps, eps, cArray1);
    float cArray2;
    cArray2 = oprepLim(uv - .1, 0.1, 0.2, vec2(5, 3));
    cArray2 = smoothstep(-eps, eps, cArray2);
    res = max(cArray1, cArray2);
    col = mix(shapeCol, col, res);
    return col;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 uv = vec2(fragCoord-.5*iResolution.xy)/ iResolution.y;
    vec3 col = drawScene(uv);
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
