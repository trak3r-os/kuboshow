// Mando: 4 = Zoom
// Mando: 1 = Colorscale
// Mando: 2 = Smoothness
// Mando: 3 = Spokes
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a diamond pattern in CMYK colors using a zigzag effect and smooth transitions between hues.
#define PI (3.14159265358979)
#define HEX(x) (vec3((ivec3(x) >> ivec3(16, 8, 0)) & 255)/255.)
#define SMOOTHNESS (0.02 * (0.2 + 1.6 * mando2))
vec3 getColor(float r) {
    r = fract(r);
    float mix0 = smoothstep(0.00, 0.00 + SMOOTHNESS, r);
    float mix1 = smoothstep(0.25, 0.25 + SMOOTHNESS, r);
    float mix2 = smoothstep(0.50, 0.50 + SMOOTHNESS, r);
    float mix3 = smoothstep(0.75, 0.75 + SMOOTHNESS, r);
    vec3 color0 = HEX(0x009BE8);
    vec3 color1 = HEX(0xEB0072);
    vec3 color2 = HEX(0xfff100);
    vec3 color3 = HEX(0x000000);
    return (
        color0 * (mix0 - mix1) +
        color1 * (mix1 - mix2) +
        color2 * (mix2 - mix3) +
        color3 * (mix3 - mix0 + 1.)
    );
}
float zigzag(float x) {
    return 1. - abs(1. - fract(x) * 2.);
}
#define SPOKES (8. * (0.2 + 1.6 * mando3))
#define COLORSCALE (0.4 * (0.2 + 1.6 * mando1))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float time = fract(iTime / 2.);
    float scale = length(iResolution.xy);
    vec2 uv = (fragCoord / scale
	- (iResolution.xy / scale / 2.)) * 2.;
    float r = log(length(uv)) + (1.0 + 0.02 * sin(time * 2. * PI));
    float theta = fract(atan(uv.y, uv.x) / (2. * PI));
    float val = fract(
      COLORSCALE * (
        zigzag(r + 2. * time + 0.3 *  sin(time * PI * 2.)) +
        zigzag(0.2 * r + SPOKES * theta + 1. * time)
      ) +
      -0.1 * r + time
    );
    vec3 col = getColor(val);
    fragColor = vec4(col,1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando4 - 0.5) * 2.0);
    p = p / z;
    mainImage_orig(fragColor, p + c0);
}
