// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Num
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a gold noise effect with rain-like movement and color gradation using the HSV color space.
#define NUM (40. * (0.2 + 1.6 * mando1))
vec3 rgb2hsv(vec3 c)
{
    vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
    float d = q.x - min(q.w, q.y);
    float e = 1.0e-10;
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x);
}
vec3 hsv2rgb(vec3 c)
{
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}
float PHI = 1.61803398874989484820459;
float gold_noise(in vec2 xy, in float seed){
       return fract(tan(distance(xy*PHI, xy)*seed)*xy.x);
}
float rainx(vec2 p)
{
	float tailLen = 10.;
    vec2 pCells = floor(p * NUM);
    float offset = sin(pCells.y * 15.);
    float speed =  cos(pCells.y * 3.) * .2 + .4;
    float line = fract(p.x +  speed*iTime + offset);
    return clamp(1. / pow((line * tailLen),2.),0.,3.);
}
float rainx2(vec2 p)
{
	float tailLen = 7.;
    vec2 pCells = floor(p * NUM);
    float offset = sin(pCells.y * 58.);
    float speed =  -cos(pCells.y * 3.) * .2 + .3;
    float line = fract(1.-p.x +  speed*iTime + offset);
    return clamp(1. / pow((line * tailLen),2.),0.,4.);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float intensity = rainx(uv);
    float reverseintensity = rainx2(uv);
    vec2 uvCells = floor(uv * NUM);
    vec3 col = vec3(1., .24, .7);
    vec3 hsvcol =  rgb2hsv(col);
    vec3 hsvcol2 = hsvcol;
    hsvcol.x = fract(hsvcol.x + gold_noise(uvCells.yy, 2.));
    hsvcol2.x =fract(hsvcol.x + gold_noise(uvCells.yy, 5.));
    hsvcol.z *= .6;
    hsvcol2.z *= .6;
    col = hsv2rgb(hsvcol);
    vec3 col2 = hsv2rgb(hsvcol2);
    fragColor.xyz = clamp(col2 * intensity + col * reverseintensity,0.,7.);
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
