// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates distorted wavy bars with a time-dependent wave effect and animated chart
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = fragCoord.xy / iResolution.xy;
    float barWidth = .3 / float(iResolution.x) * 10.0;
    float barHeight = (sin(uv.x * 12.0 + iTime) + 1.) * .5;
    float radius = length(uv);
    float wave = sin(iTime * 1.5 + radius * 1.0);
    uv *= 2.*mat2(cos(iTime), sin(iTime), -sin(iTime), cos(iTime));
    uv *= .4;
    float f = 1.;
    for (float i = 0.5; i < 5.2; i++) {
        f += sin(uv.x * 12.0 + iTime * .2 + i * 1.5) * .5;
        vec2 barPos = f * vec2(uv.x, barHeight);
        vec3 color = vec3(barPos.x, barPos.y, 1.0 + barPos.y);
        float chart = f * smoothstep(barPos.y, fract(barPos.y * 2.) + 2.* barWidth, fract(uv.y * 12.));
        chart *= sin(iTime * .02 + barPos.x * 24.0) * .5 + 3.5;
        color *= 1.1*chart;
        fragColor = vec4(color, 1.0);
    }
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
