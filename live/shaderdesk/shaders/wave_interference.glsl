// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Lambda
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that demonstrates wave interference between two sources using sinusoidal functions and dampening factors to create a visual effect.
#define LAMBDA (3.e-2 * (0.2 + 1.6 * mando1))
#define PI 3.14159
vec3 color(float v) {
    float t = v/4.+.5;
	return vec3(sin(PI/2. * t+.5),
               1. - cos(PI/2. * t),
               1. - cos(PI/2. * t - .3));
}
float destructiveDamp(float v) {
	return smoothstep(.15, .0, abs(v));
}
float waveDampening(in vec2 p, in vec2 o) {
	return exp(- LAMBDA * pow(distance(p, o), 2.));
}
float wave(in vec2 p, in vec2 o, float alpha) {
	return waveDampening(p, o) * sin(10. * distance(p, o) - alpha);
}    
float interference(in vec2 pos,  float alpha) {
	return wave(pos, vec2(5. * cos(iTime), 0.), alpha) 
        + wave(pos, vec2(-5. * cos(iTime), 0.), alpha);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float ar = iResolution.x/ iResolution.y;
	vec2 uv = 10.0 * vec2(ar * (fragCoord.x - iResolution.x / 2.)/iResolution.x,
        			(fragCoord.y - iResolution.y / 2.)/iResolution.y);
    float F = interference(uv, 20. * iTime);
    vec3 col = color(F);
    if (destructiveDamp(F) > 0.) {
    	col = col * .6 + .4 * vec3(1., 0., 1.);
    }   
    fragColor = vec4(col, 1.);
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
