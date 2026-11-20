// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Timescale
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This shader generates a colorful, dynamic pattern with smooth transitions and dithering options for image rendering.
#define DITHER 1
#if DITHER == 1
float crosshatch(vec2 xyf) {
    ivec2 xy = ivec2(xyf) & 3;
    return (float(
        + ((xy.y >> 1) & 1)
        + ((xy.x & 2) ^ (xy.y & 2))
        + ((xy.y & 1) << 2)
        + ((((xy.x) & 1) ^ (xy.y & 1)) << 3)
    ) + 0.5) / 16.;
}
float dither(float x, vec2 xyf) {
    float thres = crosshatch(xyf);
    x *= 4.;
    float y = floor(x) + step(thres, fract(x));
    return y / 4.;
}
#endif
#define HEX(x) vec3((ivec3(x) >> ivec3(16, 8, 0)) & 255) / 255.
vec3 color(float x, float side){
    vec3[] c = vec3[](
        vec3(0),
        HEX(0xe020c0),
        HEX(0xf0e040),
        HEX(0xc0ff80),
        vec3(1),
        vec3(0),
        HEX(0x8000a0),
        HEX(0x7080F0),
        HEX(0xa0ffe0),
        vec3(1)
    );
    x = clamp(x, 0., 1.) * 4.;
    int lo = int(floor(x) + 5. * side);
    return mix(
        c[lo],
        c[lo + 1],
        fract(x)
    );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (2. * fragCoord - iResolution.xy) / length(iResolution.xy);
    float t = fract(iTime / 16.);
    float r = -log(length(uv));
    float angle = atan(uv.x, -uv.y) / acos(-1.);
    float steps = floor(r * 2.);
    angle += 0.25 * steps;
    float timescale0 = 8. + steps;
    float timescale1 = 3. * (0.2 + 1.6 * mando1);
    float v0 = -1. + 2. * fract(0.5 * angle - timescale0 * (t));
    float v1 = -1. + 2. * fract(-0.5 * angle - timescale1 * (t));
    vec3 col = color(
#if DITHER == 1
        dither(max(v0, v1), fragCoord.xy)
#else
        max(v0, v1)
#endif
    , step(v0, v1));
    fragColor = vec4(col,1.0);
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
