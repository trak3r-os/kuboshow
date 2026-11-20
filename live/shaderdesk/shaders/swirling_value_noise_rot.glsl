// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a swirling pattern using value noise and rotation matrix with the option to control gaps with the mouse or use proper rotation matrix.
#define USE_WEIRD_ROTATION
vec2 u = vec2(1., 0.);
#ifdef USE_WEIRD_ROTATION
mat2 rot(float a) {
    return transpose(mat2(-sin(a), cos(a), cos(a), sin(a)));
}
#else
mat2 rot(float a) {
    return mat2(cos(a), sin(a), -sin(a), cos(a));
}
#endif
float random(vec2 p) {
    return fract(sin(dot(p, vec2(213.2358276, 89.876766))) * 13747.468464);
}
float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 s = smoothstep(0., 1., fract(p));
    float a = random(i);
    float b = random(i + u.xy);
    float c = random(i + u.yx);
    float d = random(i + u.xx);
    return mix(a, b, s.x) +
        (c - a) * s.y * (1. - s.x) +
        (d - b) * s.x * s.y;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord-.5*iResolution.xy)/iResolution.y;
#ifdef MOUSE_CONTROL
    vec2 m = iMouse.xy / iResolution.xy / vec2(2., 1.);
#else
    vec2 m = vec2(.24, .3);
#endif
    float n = noise(rot(.3*iTime + uv.x * uv.y * 2.)*uv*min(iTime+2., 30.) + 10.*max(iTime, 30.));
    float gap = .25;
    vec3 col = vec3(.0, 0., .2);
    col += vec3(1., .95, 1.)*smoothstep(m.x, m.y, n);
    col -= vec3(.8, 1., 1.)*smoothstep(m.x + gap, m.y + gap, n);
    fragColor = vec4(col,1.0);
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
