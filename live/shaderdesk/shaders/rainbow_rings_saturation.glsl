// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Looplen
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates a rainbow rings effect with adjustable saturation and distortion using log distance for perspective/tunnel effect, and sin functions to create the color gra
#define TAU (6.283185307)
#define LOOPLEN (4. * (0.2 + 1.6 * mando1))
vec3 sat(vec3 rgb)
{
    const vec3 W = vec3(0.2125, 0.7154, 0.0721);
    vec3 intensity = vec3(dot(rgb, W));
    return mix(intensity, rgb, 2.5);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float time = fract(iTime / LOOPLEN);
    vec2 uv = ( 2.* fragCoord - iResolution.xy ) / length(iResolution.xy);
    float dist = log(uv.x * uv.x + uv.y * uv.y);
    float angle = atan(uv.y, uv.x);
    vec3 chanTime = 0.01 * vec3(-1, 0, 1) + time;
    vec3 zoomTime = 1. * chanTime + 2.5 * sin(TAU * chanTime + dist * 0.5);
    vec3 col = smoothstep(-1.0, 1.0, sin(
        dist * 7. + zoomTime * TAU
    ));
    col += 0.3 * sin(dist * 4.5 + 3. * angle + (time + vec3(1, 0, 1) / 12.) * TAU);
    fragColor = vec4(
        sat(col), 1.0
    );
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
