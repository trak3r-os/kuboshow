// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Freq
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates stripes with a sine function and smoothstep
float sqWave(float x, float freq, float amp) {
    return abs(mod(floor(x * freq), 2.f * amp));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float xy = fragCoord.x + fragCoord.y;
    float freq = 0.03 * (0.2 + 1.6 * mando1);
    float rSine = smoothstep(0., 1., sin(xy * freq));
    float gSine = smoothstep(0., 1., sin(xy * freq + iTime));
    float bSine = smoothstep(0., 1., sin(xy * freq - iTime));
    float r = rSine;
    float g = gSine;
    float b = bSine;
    vec4 col = vec4(r, g, b, 1.0);
    fragColor = col;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
