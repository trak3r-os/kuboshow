// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a color gradient using a palette function with time-varying palettes and applies it to an image, creating a dynamic color transition.
vec3 palette( in float t )
{
    vec3 a = vec3(0.538, 0.538, 0.318);
    vec3 b = vec3(0.352, 0.358, 0.538);
    vec3 c = vec3(0.848, 0.718, 0.988);
    vec3 d = vec3(.042, 0.442, 0.667);
    return a + b*cos( 6.28318*(c*t+d) );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
  vec2 uv = fragCoord / iResolution.xy * 2.0 - 1.0;
  uv.x *= iResolution.x/iResolution.y;
  float d = length(uv.y);
  vec3 col = palette(d+iTime*.25);
  d = sin(d*5.0 -iTime/2.0)/10.0;
  d = abs(d);
  d = 0.02/d;
  col *= d;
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
