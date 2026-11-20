// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Tile Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a procedural grid noise texture using a tile-based approach and smoothstep interpolation for transitions between tile samples.
float hash11(float p);
float hash21(vec2 p);
float noise(float x);
float noise(vec2 x);
float noise(vec3 x);
#define TILE_SIZE (50.0 * (0.2 + 1.6 * mando1))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ){
    vec2 uv = (fragCoord-0.5*iResolution.xy)/iResolution.y;
    vec3 col = vec3(0.0);
    float t = iTime;
    vec2 suv = uv*TILE_SIZE;
    vec2 id = floor(suv);
    vec2 f = suv-id.x;
    vec2 p = (id+0.5)/TILE_SIZE;
    vec2 d = f-0.5;
    float length = noise(id+t);
    for (int i=0; i<3; i++){
        uv += vec2(length*7.0+id.y*0.3);
        col += vec3(length, uv.x, uv.x-length);
        col *= noise(t);
    }
    fragColor = vec4(col,1.0);
}
float hash11(float p) { p = fract(p * 0.011); p *= p + 7.5; p *= p + p; return fract(p); }
float hash21(vec2 p) {vec3 p3 = fract(vec3(p.xyx) * 0.13); p3 += dot(p3, p3.yzx + 3.333); return fract((p3.x + p3.y) * p3.z); }
float noise(float x) {
    float i = floor(x);
    float f = fract(x);
    float u = f * f * (3.0 - 2.0 * f);
    return mix(hash11(i), hash11(i + 1.0), u);
}
float noise(vec2 x) {
    vec2 i = floor(x);
    vec2 f = fract(x);
	float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(a, b, u.x) + (c - a) * u.y * (1.0 - u.x) + (d - b) * u.x * u.y;
}
float noise(vec3 x) {
    const vec3 step = vec3(110, 241, 171);
    vec3 i = floor(x);
    vec3 f = fract(x);
    float n = dot(i, step);
    vec3 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix( hash11(n + dot(step, vec3(0, 0, 0))), hash11(n + dot(step, vec3(1, 0, 0))), u.x),
                   mix( hash11(n + dot(step, vec3(0, 1, 0))), hash11(n + dot(step, vec3(1, 1, 0))), u.x), u.y),
               mix(mix( hash11(n + dot(step, vec3(0, 0, 1))), hash11(n + dot(step, vec3(1, 0, 1))), u.x),
                   mix( hash11(n + dot(step, vec3(0, 1, 1))), hash11(n + dot(step, vec3(1, 1, 1))), u.x), u.y), u.z);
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
