// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Amplitude
// Mando: 2 = Frequency
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a turbulent pattern with noise functions and sinusoidal oscillations
//! iChannel0 = texture:noise_grid filter=linear edge=repeat
// Value noise: the four corners and their blend are one read of a table of random numbers (noise_grid.png).
float noise(vec2 p){
    vec2 fl = floor(p), t = p - fl;
    return texture(iChannel0, (fl + .5 + t * t * (3. - 2. * t)) / 256.).r;
}
mat2 rotate(float a){
    float ca=cos(a), sa=sin(a);
    return mat2(
        ca, -sa,
        sa,  ca
    );
}
vec3 randCol(float i){
    return fract(cos(vec3(13.32, 38.76, 31.83)*45.14*i))+vec3(.1, .2, .8);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord - .5*iResolution.xy)/iResolution.y;
    float t = .8*iTime;
    uv *= rotate(.5*t - log(20.*length(uv)));
    float lacunarity = 2.0;
    float gain = .6;
    float amplitude = 0.4 * (0.2 + 1.6 * mando1);
    float frequency = 1. * (0.2 + 1.6 * mando2);
    float n = 0.;
    for(int i =0; i<6; i++){
        n += amplitude * noise(frequency*uv);
        frequency *= lacunarity;
        amplitude *= gain;
    }
    float val = 20.*n + .9*t;
    fragColor = vec4(randCol(floor(val)) - .3*(1. - fract(val)),1.0);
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
