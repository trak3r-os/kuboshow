// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Twopi
// Mando: 2 = Halfpi
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that cycles through a color gradient based on mouse movement and time.
#define PI 3.14159265358
#define TWOPI (6.28318530718 * (0.2 + 1.6 * mando1))
#define HALFPI (1.57079632679 * (0.2 + 1.6 * mando2))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    vec3 m = iMouse.xyz/iResolution;
    vec3 mt = TWOPI*cos(m+0.1*iTime);
    vec3 col = 0.5 + 0.5*cos(TWOPI*uv.xyx+vec3(PI,-PI,0)+mt);
    fragColor = vec4(col,1.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando3 - 0.5) * 2.0);
    p = p / z;
    float a = (mando4 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    mainImage_orig(fragColor, p + c0);
}
