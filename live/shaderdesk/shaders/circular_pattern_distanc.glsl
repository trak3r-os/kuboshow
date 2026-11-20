// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that distorts the image with a circular pattern based on the distance from the center.
float f(float x){
    return 1.0 - pow(cos(3.141 * x), 3.0);
}
float circ(float x, float y, float r){
    return f(clamp(1.0 - pow(pow(mod(x, 2.0*r)/r-1.0, 2.0) + pow(mod(y,2.0*r)/r-1.0, 2.0), 0.5), 0.0, 1.0));
}
float distorted(float x, float y, float r, float cx ,float cy, float intensity){
    return circ(
               (x - cx) * intensity + cx,
               (y - cy) * intensity + cy,
               r
           );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float r = iResolution.x / 20.0;
    float x = fragCoord.x + iTime * r;
    float y = fragCoord.y;
    float cx = iResolution.x / 2.0 + iTime * r;
    float cy = iResolution.y / 2.0;
    fragColor.r = distorted(x, y, r, cx, cy, 1.05);
    fragColor.g = distorted(x, y, r, cx, cy, 1.10);
    fragColor.b = distorted(x, y, r, cx, cy, 1.15);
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
