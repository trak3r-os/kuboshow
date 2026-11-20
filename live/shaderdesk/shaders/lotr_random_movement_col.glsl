// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a dynamic Lord of the Rings-inspired effect with random movement and color variations
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (2.*fragCoord.xy - iResolution.xy) / iResolution.y;
    float dist = dot(uv, uv) / 2.0 - 0.25;
    float quadrantDiv = uv.y / (uv.x + 0.001);
    float ax_ = quadrantDiv / (0.77 + 0.21*quadrantDiv*quadrantDiv) + sin(iTime)/2.0 - 0.5;
    vec4 a = ax_ + vec4(0, 1.5, 3, 4.5);
    vec4 b = 1.6 * a * (3.14 - a) / (50. - 4.*a*(3.14 - a));
    vec4 b_ = b.yzwx;
    vec4 bg = max(dist - b, b_ - dist);
    float dot_ = dot(clamp(vec4(0.), bg * 720., vec4(72.)), b);
    vec3 rgb = dot_ * (b.rgb - 0.15);
    fragColor = vec4(rgb, 1.);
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
