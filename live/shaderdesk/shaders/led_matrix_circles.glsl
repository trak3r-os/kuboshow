// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Main Bloom Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: Create an LED matrix-like grid of circles with a pixelated appearance and varying circle radius based on the sampled pixel brightness. Add shimmer to the edges to simulate animation without actual animation, and adjust the circle's brightness using the Protogen function.
#define MAIN_BLOOM_ITERATIONS 3
#define MAIN_BLOOM_SIZE (0.005 * (0.2 + 1.6 * mando1))
#define PHOSPHOR_COL vec4(0.35, 0.55, 1.0, 0.0)
#define PI 3.141592
precision highp float;
float rand(float s){
    return fract(sin(s * 12.9898 ) * 43758.5453);
}
float sdLine(vec2 p, vec2 a, vec2 b, float r) {
	p -= a;
	b -= a;
	float d = length(p - b * clamp (dot (p, b) / dot (b, b), 0.0, 1.0));
	return d - r;
}
float sdCircle(vec2 p, vec2 center, float radius) {
    return length(center - p) - radius; 
}
float sdProtogen(vec2 uv, vec2 res) {
    vec2 uv2 = uv;
    uv2.y = uv.y * (res.y / res.x);
    float smileTween = sin(iTime)+sin(3.0*iTime)/3.0+sin(5.0*iTime)/5.0+sin(7.0*iTime)/7.0+sin(9.0*iTime)/9.0;
    float blinkTween = mod(iTime, 10.0) > 9.9
        ? -abs(sin(4.0*2.0*PI*iTime + PI/2.0))+1.0
        : 0.0;
    float eyeInside = sdCircle(uv2, vec2(0.16, 0.39), 0.14);
    float eyeLid = sdCircle(uv2, vec2(0.06, 0.17), 0.3);
    float eyeIdle = max(-eyeLid, eyeInside); 
    float eyeSmileInside = sdCircle(uv2, vec2(0.16, 0.39), 0.14);
    float eyeSmileLid = sdCircle(uv2, vec2(0.08, 0.19), 0.3);
    float eyeSmile = max(-eyeSmileLid, eyeSmileInside); 
    float eyeBlinkInside = sdCircle(uv2, vec2(0.16, 0.39), 0.01);
    float eyeBlinkLid = sdCircle(uv2, vec2(0.08, 0.19), 0.3);
    float eyeBlink = max(-eyeBlinkLid, eyeBlinkInside); 
    float eye = mix(mix(eyeSmile, eyeIdle, smileTween), eyeBlink, blinkTween);
    float mouth0 = sdLine(uv2,  vec2(0.15,0.23),  vec2(0.22,0.19),  0.03);
    float mouth1 = sdLine(uv2,  vec2(0.22,0.19),  vec2(0.50,0.15),  0.03);
    float mouth2 = sdLine(uv2,  vec2(0.50,0.15),  vec2(0.55,0.13),  0.03);
    float mouth3 = sdLine(uv2,  vec2(0.55,0.13),  vec2(0.62,0.07),  0.03);
    float mouth4 = sdLine(uv2,  vec2(0.62,0.07),  vec2(0.68,0.12),  0.03);
    float mouth5 = sdLine(uv2,  vec2(0.68,0.12),  vec2(0.76,0.14),  0.03);
    float mouth6 = sdLine(uv2,  vec2(0.76,0.14),  vec2(0.81,0.13),  0.03);
    float mouth7 = sdLine(uv2,  vec2(0.81,0.13),  vec2(0.87,0.11),  0.03);
    float mouth8 = sdLine(uv2,  vec2(0.87,0.11),  vec2(0.92,0.07),  0.03);
    float mouth9 = sdLine(uv2,  vec2(0.92,0.07),  vec2(0.97,0.11), 0.03);
    float mouth10 = sdLine(uv2, vec2(0.97,0.11), vec2(1.01,0.12),  0.03);
    float mouthIdle = min(min(min(min(min(min(min(min(min(min(mouth0, mouth1), mouth2),
    mouth3), mouth4), mouth5), mouth6), mouth7), mouth8), mouth9), mouth10);
    float smile0 = sdLine(uv2,  vec2(0.15,0.27),  vec2(0.22,0.22),  0.03);
    float smile1 = sdLine(uv2,  vec2(0.22,0.22),  vec2(0.50,0.16),  0.03);
    float smile2 = sdLine(uv2,  vec2(0.50,0.16),  vec2(0.55,0.14),  0.03);
    float smile3 = sdLine(uv2,  vec2(0.55,0.14),  vec2(0.62,0.09),  0.03);
    float smile4 = sdLine(uv2,  vec2(0.62,0.09),  vec2(0.68,0.13),  0.03);
    float smile5 = sdLine(uv2,  vec2(0.68,0.13),  vec2(0.76,0.145),  0.03);
    float smile6 = sdLine(uv2,  vec2(0.76,0.145),  vec2(0.81,0.135),  0.03);
    float smile7 = sdLine(uv2,  vec2(0.81,0.135),  vec2(0.87,0.11),  0.03);
    float smile8 = sdLine(uv2,  vec2(0.87,0.11),  vec2(0.92,0.09),  0.03);
    float smile9 = sdLine(uv2,  vec2(0.92,0.09),  vec2(0.97,0.11), 0.03);
    float smile10 = sdLine(uv2, vec2(0.97,0.11), vec2(1.01,0.12),  0.03);
    float smile = min(min(min(min(min(min(min(min(min(min(smile0, smile1), smile2),
    smile3), smile4), smile5), smile6), smile7), smile8), smile9), smile10);
    float mouth = mix(smile, mouthIdle, smileTween);
    float noseInside = sdCircle(uv2, vec2(0.89, 0.37), 0.05);
    float noseOut = sdCircle(uv2, vec2(0.86, 0.32), 0.07);
    float nose = max(-noseOut, noseInside);
    return min(min(nose, mouth), eye) - 0.005; 
}
vec4 ledFilter(float t, vec2 uv, vec2 res) {
    vec4 c = vec4(0.0, 0.0, 0.0, 0.0);
    vec2 count = vec2(128.0 / 2.0, 75.0 / 2.0);
    vec2 uvPixel = ceil(uv * count) / count; 
    vec2 uvInsidePixel = mod(uv * count, 1.0); 
    float offset = uvPixel.y + uvPixel.x * count.x;
    float noise = rand(offset);
    float shimmerPhase = noise * 6.28;
    float shimmerTheta = t * 6.28 * noise * 40.0;
    float shimmer = sin(shimmerTheta + shimmerPhase) * noise;
    float d = sdProtogen(uvPixel, res);
    float d2 = min(d, d - shimmer * 0.002); 
    float lum = clamp(d2 * -100.0, 0.0, 1.0); 
    float radius = mix(0.0, 0.37, lum);
    float dPixel = sdCircle(uvInsidePixel, vec2(0.5, 0.5), radius);
    vec4 pxColor = PHOSPHOR_COL * lum; 
    float bloomFalloff = mix(0.0, 1.0, clamp(dPixel * 4.0 * -1.0 + 0.5, 0.0, 1.0));
    c += bloomFalloff * 2.0 * pxColor;
    return c;
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord.xy / iResolution.xy;
    vec4 c = vec4(0.0, 0.0, 0.0, 0.0);
    float t = mod(iTime, 1000.0);
    c = ledFilter(t, uv, iResolution.xy);
    fragColor = c;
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
