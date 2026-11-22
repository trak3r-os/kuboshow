// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a circular waterfall effect with varying colors and speed based on time
float PI = 3.14159;
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float TAU = PI * 2.;
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    vec2 uv2 = fract(uv * 10.);
    float th = atan(uv.y, uv.x);
    float t = sin(iTime);
    float m = 0.5 + 5. * 0.5 * (1. + sin(iTime));
    float n = 0.1 + 0.5 * 0.5 * (1. + sin(iTime * 0.4));
    float f = pow(0.5 * (1. + sin(th * 2. + pow(length(uv), n) * TAU * 15. - iTime * 8.)), m);
    float p = 0.5 * (1. + sin(th * 33. + length(uv) * TAU * 5. + iTime * 20.));
    vec3 col = vec3(f * p);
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
