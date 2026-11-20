// Mando: 4 = Zoom
// Mando: 1 = D Scale
// Mando: 2 = D Speed
// Mando: 3 = Scale
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a random color pattern with fractal-like shapes and a hue gradient based on pixel coordinates and time.
mat2 rot(float deg) {
    float s = sin(deg);
    float c = cos(deg);
    return mat2(c, -s, s, c);
}
vec3 pal(vec3 off) {
    return 0.5 + 0.5*cos(off+vec3(0,2,4));
}
float nsin(float deg) {
    return sin(deg) * 0.5 + 0.5;
}
float rand(vec2 seed) {
    return fract(sin(dot(seed,vec2(12.9898,78.233))) * 43758.5453);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    #define scale (20. * (0.2 + 1.6 * mando3))
    vec2 uv = fragCoord/iResolution.x * scale;
    vec2 offset = vec2(iTime * 0.1);
    vec2 guv = fract(uv + offset) * 2. - 1.;
    vec2 gid = floor(uv + offset) * 2.;
    vec3 col = vec3(1.);
    float dScale = 0.3 * (0.2 + 1.6 * mando1);
    float dSpeed = 2. * (0.2 + 1.6 * mando2);
    float diag = 1.- max(nsin((gid.x-gid.y - iTime*dSpeed) * dScale), nsin((gid.x+gid.y + iTime*dSpeed) * dScale));
    col *= smoothstep(1., .8, length(guv) + smoothstep(0., .5, diag));
    if (rand(gid) < rand(gid.yx)) {
        col *= pal(vec3(rand(gid)*100.));
    }
    fragColor = vec4(col,1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando4 - 0.5) * 2.0);
    p = p / z;
    mainImage_orig(fragColor, p + c0);
}
