// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a pattern of overlapping circles with varying colors and sizes, evolving over time.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord - vec2(0, iResolution.y) / 2.) / iResolution.x;
    vec3 col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(4,0,2));
    vec2 guv = uv;
    float a = sin(0.5 * iTime);
    uv.x = mix(1. - uv.x, uv.x, 0.5 * (sign(a) + 1.));
    uv *= exp(0.01 * iTime);
    float clamped_a = 1. / min(1. / abs(a), 30.) * sign(a);
    uv.x = -log(uv.x) / clamped_a;
    uv.y *= (1. / (1. - 1. / exp(clamped_a))) * exp(a * floor(uv.x));
    uv = 2. * (mod(uv + vec2(0, 0.5), 1.) - 0.5);
    vec2 abs_uv = abs(uv);
    if(length(abs_uv) < 1.) {
        col = 0.5 + 0.5*cos(iTime + guv.xyx + vec3(2,0,4));
    }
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
