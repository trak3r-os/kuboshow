// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Pi X
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a flag of the Slovak Republic with a gradient and random noise effect.
vec2 RES = vec2(1920,1080);
#define PI_x_2 (6.28318530718 * (0.2 + 1.6 * mando1))
float rand(vec2 co){
    return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    vec2 step = floor(uv*RES) / RES;
    float changeRate = rand(step);
    vec3 col = mix(vec3(1,0,0), vec3(1,1,1), uv.x);
    col.xy *= cos(vec2(col.y, col.z) * PI_x_2) + .9;
    vec3 col_t = 2.0 * cos(changeRate*iTime) * col;
    fragColor = vec4(col_t, 1.0);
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
