// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a colorful line pattern with varying intensities based on sinusoidal functions and time.
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord ) {
    vec3 rColor = vec3(0.9, 0.0, 0.3);
    vec3 gColor = vec3(0.0, 0.9, 0.3);
    vec3 bColor = vec3(0.0, 0.3, 0.9);
    vec3 yColor = vec3(0.9, 0.5, 0.3);
    vec2 p = (fragCoord.xy * 2.0 - vec2(iResolution.x,iResolution.y));
    p /= min(iResolution.x, iResolution.y);
    float a = sin(p.y * 1.5 - iTime * 0.1) / 1.0;
    float b = tan(p.y * 1.5 - iTime * 0.2) / 1.0;
    float c = sin(p.y * 1.5 - iTime * 0.3 + 3.14) / 1.0;
    float d = cos(p.y * 1.5 - iTime * 0.5 + 3.14) / 1.0;
    float intesity = sin(p.y * 0.5 - iTime * 0.75 + 3.14) / 7.0;
    float e = intesity + 0.05 / abs(p.x + a);
    float f = 0.09 / abs(p.x + b);
    float g = 0.09 / abs(p.x + c);
    float h = 0.09 / abs(p.x + d);
    vec3 destColor = rColor * e + gColor * f + bColor * g + yColor * h;
    fragColor = vec4(destColor, 1.0);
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
