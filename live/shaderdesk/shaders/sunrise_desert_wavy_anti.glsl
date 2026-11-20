// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Acc
// Mando: 2 = M Pi
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a sunrise in the desert with a wavy effect on the skies and antialiasing.
#define M_PI2 (6.2831853 * (0.2 + 1.6 * mando2))
#define ACC (50. * (0.2 + 1.6 * mando1))
void mainImage_orig(out vec4 pixColor, in vec2 pixCoord) {
  float ratio = pixCoord.y / iResolution.y / 2.;
  float radius = iResolution.y / 3.;
  float timeLoop = mod(iTime, iResolution.x / ACC);
  vec2 circ = vec2(timeLoop * ACC, iResolution.y / 2. + sqrt(timeLoop) * ACC);
  float circleAdvance = circ.x / iResolution.x * 10.;
  float dist = length(pixCoord - circ);
  float wave = sin(pixCoord.x * M_PI2 / iResolution.x) * iResolution.y / 50. + iResolution.y / 2.;
  float advancedCirc = circleAdvance * .03;
  if (dist <= radius && pixCoord.y >= wave) pixColor = vec4(advancedCirc + .1 + abs(dist / radius - 1.), advancedCirc + .2 + abs(dist / radius - 1.), advancedCirc + .8, 1.);
  else if (dist > radius && pixCoord.y > wave) pixColor = vec4(advancedCirc + .1, advancedCirc + .2, advancedCirc + .8, 1.);
  else pixColor = vec4(circleAdvance * .08 + ratio, circleAdvance * .04 + ratio, .05, 1.);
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
