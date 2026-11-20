// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Scale Factor
// Mando: 2 = Border Width
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This is a shader code written in GLSL language that generates a fractal pattern with a colorful and textured appearance, using a combination of mathematical operations, trigonometr
const float PI = 3.141592654;
const float TWO_PI = 6.283185307;
const vec3 white =      vec3(1.,   1.,   1.  );
const vec3 black =      vec3(0.,   0.,   0.  );
const vec3 cyan =       vec3(0.0,  1.,   0.84);
const vec3 magenta =    vec3(1.0,  0.,   1.0 );
const vec3 blue =       vec3(0.0,  0.6,  0.84);
const vec3 gold =       vec3(1.0,  0.84, 0.66);
const vec3 orange =     vec3(1.0,  0.2,  0.0 );
const vec3 yellow =     vec3(1.0,  1.0,  0.0 );
const vec3 dark_blue =  vec3(0.0,  0.05, 0.15);
const vec3 crimson =    vec3(0.76, 0.0,  0.42);
vec3[] cols = vec3[](magenta, cyan, crimson, blue, orange, yellow);
int cl = cols.length();
vec3 hue2rgb(float hue)
{
    float R = abs(hue * 6. - 3.) - 1.;
    float G = 2. - abs(hue * 6. - 2.);
    float B = 2. - abs(hue * 6. - 4.);
    return clamp(vec3(R,G,B), 0., 1.);
}
vec3 rgb2hcv(vec3 rgb) {
    vec4 P = (rgb.g < rgb.b) ? vec4(rgb.bg, -1.0, 2.0/3.0) : vec4(rgb.gb, 0.0, -1.0/3.0);
    vec4 Q = (rgb.r < P.x) ? vec4(P.xyw, rgb.r) : vec4(rgb.r, P.yzx);
    float C = Q.x - min(Q.w, Q.y);
    float H = abs((Q.w - Q.y) / (6. * C + 1.e-10) + Q.z);
    return vec3(H, C, Q.x);
}
vec3 hsl2rgb(vec3 hsl) {
    vec3 rgb = hue2rgb(hsl.x);
    float C = (1. - abs(2. * hsl.z - 1.)) * hsl.y;
    return (rgb - 0.5) * C + hsl.z;
}
vec3 rgb2hsl(vec3 rgb) {
    vec3 HCV = rgb2hcv(rgb);
    float L = HCV.z - HCV.y * 0.5;
    float S = HCV.y / (1. - abs(L * 2. - 1.) + 1.e-10);
    return vec3(HCV.x, S, L);
}
float tileIndex;
float arg(vec2 z) {
    return atan(z.y, z.x);
}
vec2 polar(float r, float phi) {
    return vec2(r * cos(phi), r * sin(phi));
}
vec2 times(vec2 v, vec2 w) {
    return vec2(v.x * w.x - v.y * w.y, v.x * w.y + v.y * w.x);
}
vec2 rotate(vec2 v, float phi) {
    return times(v, polar(1.0, phi)) ;
}
float om(float x) {
	return 1. - x;
}
vec3 om(vec3 v) {
	return 1. - v;
}
float op(float x) {
	return 1. + x;
}
float nsin(float x) {
	return op(sin(x)) * 0.5;
}
float ncos(float x) {
	return op(cos(x)) * 0.5;
}
float sqrtp(float x) {
	return sqrt(x < 0. ? -x : x);
}
float nmmod(float x, float y) {
	float xmn = 2. * mod(x, y) / y;
    return xmn < 1. ? xmn : om(xmn);
}
vec3 omss(float mn, float mx, vec3 val) {
	return om(smoothstep(mn, mx, val));
}
vec2 nmouse() {
	return iMouse.xy / iResolution.xy;
}
vec3 drawBorder(vec3 col, float b, vec3 insetColour, vec2 pp, vec2 hr, float tileIndex) {
    if (tileIndex != -1.) {
    	pp -= hr / 2.;
        pp = rotate(pp, 0.3 * iTime * tileIndex / 4.);
        pp = pp + vec2(cos(iTime) + tileIndex * cos(iTime * 2.), sin(iTime) + 16. * cos(iTime / tileIndex)) * 4.;
    }
    if ((pp.x > b - 1. && pp.x <= b + 1.) || (pp.x > hr.x - b - 1. && pp.x < hr.x - b + 1.)) col = insetColour;
    if ((pp.y > b - 1. && pp.y <= b + 1.) || (pp.y > hr.y - b - 1. && pp.y < hr.y - b + 1.)) col = insetColour;
    col *= step(b, pp.x);
    col *= step(b, pp.y);
    col *= (1. - step(hr.x - b, pp.x));
    col *= (1. - step(hr.y - b, pp.y));
    return col;
}
vec3 mainCode(vec2 pixel, vec2 res) {
    float time = iTime;
    float tileDim = 1.;
    float numTiles = tileDim * tileDim;
    vec2 pp = pixel;
    vec2 hr = res / tileDim;
    float scaleFactor = 1.0 * (0.2 + 1.6 * mando1);
    vec2 n = vec2(float(int(pixel.x / res.x * tileDim)), float(int(pixel.y / res.y * tileDim)));
    float tile = numTiles -(n.y * tileDim + n.x) - 1.;
    float toe = fract(tile / 2.) * 4. - 1.;
    float tile2 = tile * tile;
    pp.x -= hr.x * n.x;
    pp.y -= hr.y * n.y;
    vec2 q = pp / hr - 0.5;
    q /= scaleFactor;
    q *= 16. * op(nmmod(time, 111.));
    q = rotate(q, time / 4.);
    vec3 col = mix(yellow, crimson, sin(q.y) );
	float lambda = 64.;
    float mt = mod(time, lambda);
    float rmin = (mt < 14. ? 14. - mt : 0.) / 20.;
    col *= step(rmin, length(q) * cos(arg(q) * time));
    col.g *= ncos(time * 0.25);
    col.b = ncos(TWO_PI * sin(length(q) * mod(time, 277.)));
    return col;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    float borderWidth = 6. * (0.2 + 1.6 * mando2);
    vec3 borderInsetLineColour = white;
 	vec3 col = mainCode(fragCoord, iResolution.xy);
    col = drawBorder(col, borderWidth, borderInsetLineColour, fragCoord, iResolution.xy, -1.);
    fragColor = vec4(col, 1.0);;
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
