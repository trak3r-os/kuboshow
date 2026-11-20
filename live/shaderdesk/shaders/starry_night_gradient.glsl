// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Steps
// Mando: 2 = Looplen
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates a starry night sky with a gradient background and spiky stars.
#define HEX(x) vec3((ivec3(x) >> ivec3(16, 8, 0)) & 255) / 255.
float smootherstep(float edge0, float edge1, float x) {
  x = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0);
  return x * x * x * (x * (x * 6. - 15.) + 10.);
}
float softsquare(float x) {
    float x2 = abs(2. * fract(x) - 1.);
    return smoothstep(0.1, 0.9, x2);
}
vec3 gradient(float r) {
    float mix0 = smootherstep(0.00, 0.25, r);
    float mix1 = smootherstep(0.25, 0.50, r);
    float mix2 = smootherstep(0.50, 0.75, r);
    float mix3 = smootherstep(0.75, 1.00, r);
    vec3 color0 = HEX(0x8000E8);
    vec3 color1 = vec3(1.);
    vec3 color2 = HEX(0xEB0072);
    vec3 color3 = vec3(0.);
    return (
        color0 * (mix0 - mix1) +
        color1 * (mix1 - mix2) +
        color2 * (mix2 - mix3) +
        color3 * (mix3 - mix0 + 1.)
    );
}
float spikes(float x) {
    x = 1. - abs(sin(x));
    return x * x;
}
float dither(float raw, vec2 pos) {
    #define steps (8. * (0.2 + 1.6 * mando1))
    float grid = mod(pos.x+pos.y+1., 2.) + 0.5*mod(pos.x, 2.);
    return floor(raw * steps + 0.25 * grid) / steps;
}
#define LOOPLEN (8.0 * (0.2 + 1.6 * mando2))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float time = fract(0.5 + iTime / LOOPLEN);
    const float PI = 3.14159265;
    float hue = time * 2. * PI;
    float scale = distance(iResolution.x, iResolution.y);
    vec2 uv = fragCoord / scale;
	uv -= vec2(iResolution.x / scale, iResolution.y / scale) / 2.;
    uv *= 2.0;
    float dist = log(uv.x*uv.x+uv.y*uv.y);
    float angle = atan(uv.y, uv.x);
    const float spokes = float(4) / 2.;
    const float spokes2 = float(81) / 2.;
    float s1 = spikes(angle * spokes  + time * 2. * PI);
    float s2 = spikes(angle * spokes2 - time * 2. * PI);
    vec3 color = gradient(
        fract(
        (2.8 * dist * cos(3.0 * (time - 0.5)))
        + (3. * tan((time - 0.5) * 2.8))
        - 0.8 * s1
        - 0.3 * s2
        )
    );
    fragColor = vec4(
        color,
        1
    );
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
