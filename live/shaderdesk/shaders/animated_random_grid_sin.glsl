// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates an animated random colors grid regenerated over time using the sine function and a Perlin noise algorithm.
float random (in vec2 st) {
    return fract(sin(dot(st.xy, vec2(12.9898,78.233))) * 43758.5453123);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 st = vec2(fragCoord.xy / iResolution.xy);
    float subdivisions = 10.0;
    float xf = st.x * subdivisions;
    float yf = st.y * subdivisions;
    float rng = floor(sin(iTime * 0.3) * 5.0 + 6.0);
    int x = int(xf) * int(rng);
    int y = int(yf) * int(rng);
    float r = random(vec2(x , x));
    float g = random(vec2(x, y));
    float b = random(vec2(y, y));
    vec3 color = vec3(r, g, b);
    fragColor = vec4(color, 1.0);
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
