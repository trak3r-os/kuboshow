// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Zoom Speed
// Mando: 2 = Ring Spacing
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a dizzying effect of objects appearing closer as the viewer's perspective changes, using a color gradient and swirling motion blur based on the distance from 
#define TAU (6.283185307)
#define HEX(x) vec3( ( ivec3(x) >> ivec3(16,8,0) ) & 255 ) / 255.
vec3 color(float x){
    const int colorCount = 8;
    vec3[] c = vec3[](
        HEX(0xb810b0),
        HEX(0xe020c0),
        HEX(0xf0e040),
        HEX(0xc0ff80),
        vec3(1),
        HEX(0xa0ffe0),
        HEX(0x7080F0),
        HEX(0x8000a0)
    );
    x *= float(colorCount);
    int lo = 1048576 + int(floor(x));
    return mix(
        c[lo % colorCount],
        c[(lo + 1) % colorCount],
        fract(x)
    );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
  float time = fract(iTime / 4.0);
  float scale = max(iResolution.x, iResolution.y);
  vec2 uv = (gl_FragCoord.xy - 0.50 * iResolution.xy) / scale;
  vec2 sep = vec2(sin(time * TAU * 0.5), cos(time * TAU * 0.5)) * 0.1;
  #define zoomSpeed (9. * (0.2 + 1.6 * mando1))
  #define ringSpacing (0.8 * (0.2 + 1.6 * mando2))
  float dist = log(length(uv));
  float distA = log(length(uv - sep) * ringSpacing) - zoomSpeed * time;
  float distB = log(length(uv + sep) * ringSpacing) - zoomSpeed * time;
  float alphaA = step(0.8, fract(distA));
  float alphaB = step(0.8, fract(distB));
  vec3 colA = alphaA * color(time * 0.5);
  vec3 colB = alphaB * color(time * 0.5 + 0.5);
  vec3 col = mix(
  colA + colB,
  vec3(1.),
  clamp(alphaA + alphaB - 1.,
   0., 1.));
  float swirl = step(
    0.7,
    fract(
      dist * 4.
    + atan(uv.y, uv.x) * 8. / TAU
    + time * 8.
    )
  );
  col += smoothstep(-1.0, -0.6, dist) * swirl;
  fragColor = vec4(
    col, 1.0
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
