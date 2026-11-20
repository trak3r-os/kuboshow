// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a checkerboard pattern with a strobe effect and variable size and angle of the grid lines.
const float PI = 3.14159265;
const float PI_2 = PI / 2.;
float fold(float x) {
    return abs(mod(x, 2.0) - 1.0);
}
float smoothThres(float x, float strength) {
    return smoothstep(0.5 - strength, 0.5 + strength, x);
}
float smoothFold(float x, float strength) {
    return smoothThres(fold(x), strength);
}
float lineTest(vec2 pos, float angle) {
    return
        dot(
            pos
          , vec2(cos(angle),sin(angle))
        );
}
float grid(vec2 uv, float size, float angle, float smoothing) {
    float stripe1 = lineTest(uv * size, angle);
    float stripe2 = lineTest(uv * size, angle + PI_2);
    return smoothThres(fold(1.0 * stripe1 + 0.) + fold(1.0 * stripe2 + 1.) - 0.5, smoothing);
}
float grid2(vec2 uv, float size, float angle, float smoothing){
    float distZag = (0.4 * size * log(uv.x*uv.x+uv.y*uv.y));
    float angleZag = (12. * (atan(uv.y, uv.x) / PI + angle));
    return smoothThres(min(fold(1.0 * distZag) , fold(1.0 * angleZag)), smoothing)
           +
          smoothThres(min(1.0 - fold(1.0 * distZag) , 1.0 - fold(1.0 * angleZag)), smoothing)
        ;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float t = iTime;
    float scale = min(iResolution.x, iResolution.y);
    vec2 uv = fragCoord / scale;
	uv -= iResolution.xy / scale / 2.;
    uv *= 2.;
    float dist = log(uv.x*uv.x+uv.y*uv.y);
    float angle = atan(uv.y, uv.x) / PI;
    float sB = 3.;
    float sO = 0.;
    float sF = 5.0;
    float sA = 1.5;
    float sSO = 0.02;
    float sSF = 1.4;
    float sSM = 0.5;
    float sSA = 1.0;
    float aB = -0.3;
    float aO = 0.2;
    float aF = 1.5;
    float aA = 1.2;
    float aSO = 0.0;
    float aSF = 0.84;
    float aSA = 0.8;
    float gSize = sB * (1.0 + fract((sO + t) * sF) * sA + smoothFold((sSO + t) * sSF, sSM) * sSA);
    float gAngle = aB + PI * aA * (aO * fract(t * aF)) - floor((aSO + t) * aSF) * aSA;
    float ring = smoothFold(dist * 2.0 + t * 6.0 + smoothFold(t * 3.0, 0.5), 0.5);
    float spiral = smoothFold(dist * 0.80 + angle * 1. + t * 3. + PI, 0.2);
    float grid2use = smoothThres(fract(t*1.5) + 0.25, 0.01);
    float v = grid2use * grid(uv, gSize, gAngle, 0.05) + (1. - grid2use) * grid2(uv, gSize, gAngle, 0.05);
    vec3 colA0 = vec3(1.0, 0.3, 0.8);
    vec3 colA1 = vec3(0.6, 0.2, 0.0);
    vec3 colB0 = vec3(0.0, 0.8, 1.0);
    vec3 colB1 = vec3(0.0, 0.1, 0.7);
    vec3 colRing = vec3(0.2);
    vec3 col = (spiral * (v * colA0 + (1. - v) * colA1) +
        (1. - spiral) * (v * colB0 + (1. - v) * colB1) +
        colRing * (2.0 * ring - 1.0))
        * (.3 + smoothFold(t * 30., 0.1));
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
