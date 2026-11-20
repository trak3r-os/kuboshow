// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This code generates a colorful Sierpinski triangle pattern with customizable resolution and background options using GLSL shaders in a WebGL environment. The program features a var
#define PI 3.1415926535897932384626433832795
vec2 algebra(in vec4 l) {
    float a = (l.w - l.y) / (l.z - l.x);
    float b = l.y - a * l.x;
    return vec2(a, b);
}
vec2 intersect( vec4 a,  vec4 b) {
    vec2 l1 = algebra(a);
    vec2 l2 = algebra(b);
    float x = (l2.y - l1.y) / (l1.x - l2.x);
    float y = x * l1.x + l1.y;
    return vec2(x, y);
}
float random (vec2 st) {
    return fract(sin(dot(st.xy,
                         vec2(12.9898,78.233)))*
        43758.5453123);
}
float ws( float e[4], int len) {
    float d = 0.;
    for(int i = 0; i < len; i += 2) {
        if(i / 2 % 2 == 1)
            d += sin(e[i]) * e[i + 1];
        else
            d += sin(e[i]) * e[i + 1];
    }
    return d;
}
vec2 squarescale(vec2 a){
    vec2 i = iResolution.xy;
    return vec2((a.x - .5) * i.y / i.x + .5, a.y);
}
vec2 proj(vec2 a, vec2 b) {
    float c = dot(a, b) / length(a) / length(a);
    return normalize(b) * length(a) * c;
}
float pdist(vec2 p, vec2 a, vec2 b) {
    vec2 amog = proj(p - a, b - a);
    return distance(p - a, amog);
}
vec2 sierpinski(vec2 a, vec2 b, vec2 c, vec2 p, float iter) {
    vec4 ab = vec4(a, b);
    vec4 bc = vec4(b, c);
    vec4 ca = vec4(c, a);
    vec2 eab = algebra(ab);
    vec2 ebc = algebra(bc);
    vec2 eca = algebra(ca);
    vec4 ap = vec4(a, p);
    vec2 ai = intersect(ap, bc);
    float kab = distance(a, p) / distance(a, ai);
    vec4 bp = vec4(b, p);
    vec2 bi = intersect(bp, ca);
    float kbc = distance(b, p) / distance(b, bi);
    vec4 cp = vec4(c, p);
    vec2 ci = intersect(cp, ab);
    float kca = distance(c, p) / distance(c, ci);
    float d1 = pdist(p, a, b);
    float d2 = pdist(p, b, c);
    float d3 = pdist(p, c, a);
    d1 /= pdist(c, a, b);
    d2 /= pdist(a, b, c);
    d3 /= pdist(b, c, a);
    float rez = pow(2.0, iter);
    int q = int(d1 * rez);
    int r = int(d2 * rez);
    int t = int(d3 * rez);
    return vec2(
        float(bool(q&t&r)),
        float(0.0 <= kab && kab < 1.0 && 0.0 <= kbc && kbc <= 1.0 && 0.0 <= kca && kca < 1.0)
    );
}
float iter = 4.;
int MODE = 3;
bool TRIPPY = true;
bool TBACKGROUND = true;
bool MAKESQUARE = true;
bool PINK = false;
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    vec2 a = vec2(0.05, 0.10001);
    vec2 b = vec2(0.5, 0.94);
    vec2 c = vec2(0.95, 0.1);
     if(MODE == 1) {
        a += vec2(0., ws(float[](iTime, 0.1, -iTime *4., 0.05), 4));
        b += vec2(0.2*(smoothstep(-0.7,0.7,sin(iTime * 3.)) - 0.7),0);
        c += vec2(0.,0.);
    }
    else if(MODE == 2){
        a += vec2(0.1 * random(vec2(0., float(int(iTime) % 3))), 0.2*random(vec2(0., float(int(iTime) % 4))));
        b += vec2(0.1 * random(vec2(0., float(int(iTime + 1.) % 3))), 0.1*random(vec2(0., float(int(iTime) % 10))));
        c += vec2(0.15 * random(vec2(0., float(int(iTime) % 4))), 0.19*random(vec2(0., float(int(iTime * .5) % 10))));
    }
    else if(MODE == 3) {
        float t = iTime * .5, r = 0.2, s = 0.3;
        vec2 ro = vec2(r * cos(t), r * sin(t)) + vec2(.5);
        float tr = iTime * -0.5;
        a = ro + s * vec2(cos(0.+tr), sin(0.+tr));
        b = ro + s * vec2(cos(PI*2./3.+tr), sin(PI*2./3.+tr));
        c = ro + s * vec2(cos(PI*4./3.+tr), sin(PI*4./3.+tr));
    }
    else if(MODE == 4) {
        a = vec2(.5);
        float t = iTime;
        b = a + vec2(cos(t-PI/.3),sin(t-PI/.3)) * ((t / 2. / PI) - floor(t / 2. / PI) + 1.);
        c = a + vec2(cos(t-PI*2./.3),sin(t-PI*2./.3)) * ((t / 2. / PI) - floor(t / 2. / PI) + 1.);
    }
    if(MAKESQUARE) {
        a = squarescale(a);
        b = squarescale(b);
        c = squarescale(c);
    }
    if(TRIPPY) {
        iter += .5 + .5*sin(iTime * .4);
    }
    vec3 e = vec3(0.);
    vec3 f = vec3(1.);
    vec3 bkg = vec3(0.133,0.867,0.302);
    if(PINK) {
         e = vec3(0.976,0.302,0.843);
         f = vec3(0.820,0.259,0.867);
         bkg = vec3(0.729,0.043,0.957);
    }
    vec2 i = sierpinski(a, b, c, uv, iter);
    if(i.y == 1. || TBACKGROUND)
        fragColor = vec4(i.x*f + float(!bool(i.x))*e, 1.);
    else
        fragColor = vec4(bkg, 1.0);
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
