// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that plots complex functions using color gradations and contour lines.
vec3 hsv2rgb(float h, float s, float v) {
    return ((clamp(abs(fract(h+vec3(0,2,1)/3.)*6.-3.)-1.,0.,1.)-1.)*s+1.)*v;
}
vec2 cmult(vec2 z1, vec2 z2) {
    return vec2(z1.x*z2.x - z1.y*z2.y, z1.x*z2.y + z1.y*z2.x);
}
vec2 cdiv(vec2 z1, vec2 z2) {
    return 1.0/(z2.x*z2.x + z2.y*z2.y) * vec2(z1.x*z2.x + z1.y*z2.y, -z1.x*z2.y + z1.y*z2.x);
}
float carg(vec2 z) {
    float arg = atan(z.y, z.x);
    if(arg < 0.0) {
        arg = 6.28 + arg;
    }
    return arg;
}
vec2 cpow(vec2 z, float n) {
    float arg = carg(z);
    return pow(length(z), n) * vec2(cos(n*arg), sin(n*arg));
}
vec2 f(vec2 z) {
    return cdiv(cpow(z, iTime/2.0) + vec2(-1, 0), cpow(z, 2.0) + vec2(1, 1));
}
float contourInterval = 1.0;
vec3 coloring(vec2 z) {
    float zabs = length(z);
    float arg = carg(z);
    return hsv2rgb(arg/6.28, 1.0 - 0.5*pow(abs(sin(zabs*3.14/2.0/contourInterval)), 10.0), clamp(zabs, 0.0, 1.0));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = 2.0*(2.0*fragCoord.xy - iResolution.xy) / iResolution.y;
    vec2 z = f(uv);
	fragColor = vec4(coloring(z), 1.0);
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
