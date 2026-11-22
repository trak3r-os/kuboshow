// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a shifty plasma effect with sinusoidal movement and color gradation.
#define PI 3.1415926535897932384626433832795
#define change (sin(iTime) * .5 + .5)
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord) {
    float v = 0.0;
    vec2 u_k = vec2(8.0);
    float time = iTime;
    vec2 c = (fragCoord.xy / iResolution.xy) * u_k - u_k/2.0;
    float off = mix(1.0, -1.0, change);
    v += sin((c.x * off + time));
    v += sin((c.y * off + time)/2.0);
    v += sin((c.x * -off + c.y * off + time)/2.0);
    c += u_k / 2.0 * vec2(sin(time/3.0), cos(time/2.0));
    v += sin(sqrt(c.x * c.x + c.y * c.y + 1.0) + time);
    v = v / 2.0;
    float a = sin(v * mix(2.0, 2.4, change) * PI) * .5 + .5;
    float b = cos(v * mix(2.0, 2.4, change) * PI) * .5 + .5;
    vec3 col1 = vec3(a - b - .2, a, a - b - .3);
    vec3 col2 = vec3(b - a - .2, b - a - .3, b);
    fragColor = vec4(mix(col1, col2, change), 1);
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
