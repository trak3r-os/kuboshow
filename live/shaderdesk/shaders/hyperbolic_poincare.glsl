// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Brightness
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This shader creates a hyperbolic tiling effect using the Poincaré disk model for display, with interactivity enabled by allowing the user to manipulate the geometry through mouse movement.
vec3 P2H(vec2 p) {
    float E = dot(p,p);
    return vec3(2.*p, 1.+E) / (1.-E);
}
vec2 H2P(vec3 v) {
    return v.xy / (1. + v.z);
}
float doth(vec3 v, vec3 w) {
    return v.x * w.x + v.y * w.y - v.z * w.z;
}
vec3 hfold(vec3 v, vec3 n) {
    return v - 2.0 * max(0.0, doth(n,v)) * n;
}
vec3 hreflect(vec3 v, vec3 n) {
    return v - 2.0 * doth(n,v) * n;
}
const float PI = 3.1415926535897932384626;
const float T = sqrt(0.5);
const float A = -cos(PI/5.); 
const float B = sqrt(2.*A*A-1.);
#define BRIGHTNESS (6. * (0.2 + 1.6 * mando1))
const vec3 N1 = vec3(1.,0.,0.);
const vec3 N2 = vec3(-T,-T,0.);
const vec3 N3 = vec3(A,-A,B);
const int ITERS = 20;
vec3 transform(vec3 h) {
    float dx = 4. * iMouse.x / iResolution.x;
    h = hreflect(h, vec3(cosh(dx), 0, sinh(dx)));
    for (int i = 0; i < ITERS; ++i) {
        h = hfold(h, N1);
        h = hfold(h, N2);
        h = hfold(h, N3);
    }
    return h;
}
vec3 colorFundamentalDomain(vec2 p) {
    float c = BRIGHTNESS*dot(p,p);
    return vec3(c,c*c,c*c*c);
}
float inBounds(vec2 p) {
    return float(dot(p,p) < 1.);
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord) {
    vec2 p0 = (2.0 * fragCoord.xy - iResolution.xy) / iResolution.y;
    vec2 p1 = H2P(transform(P2H(p0))); 
    fragColor = vec4(colorFundamentalDomain(p1), 1.0);
    fragColor = mix(vec4(0.), fragColor, inBounds(p0));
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
