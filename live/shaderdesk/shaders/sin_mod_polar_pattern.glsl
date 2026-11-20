// Mando: 1 = Sin Time Amp
// Mando: 2 = Mod Time Amp
// Mando: 3 = Sin Amp Time Amp
// Mando: 4 = Sin Freq Max
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that uses sin and mod space of polar coordinates to create a visually interesting pattern with varying colors and intensities based on the time factor.
#define PI 3.14159265359
#define NUM_PI_DIVS 8.0
#define PI_DIV PI/NUM_PI_DIVS
#define HALF_PI_DIV PI_DIV*0.5
#define THIRD_PI_DIV PI_DIV/3.0
#define SMOOTH_HALF_INTERVAL HALF_PI_DIV*0.5
#define SIN_AMP_MAX HALF_PI_DIV*0.5
#define SIN_AMP_TIME_AMP (5.0 * (0.2 + 1.6 * mando3))
#define SIN_FREQ_MAX (100.0 * (0.2 + 1.6 * mando4))
#define SIN_FREQ_TIME_AMP 0.5
#define SIN_TIME_AMP (10.0 * (0.2 + 1.6 * mando1))
#define MOD_TIME_AMP (0.5 * (0.2 + 1.6 * mando2))
float plot(float pct, vec2 st){
  return smoothstep(pct - SMOOTH_HALF_INTERVAL, pct, st.y)
      - smoothstep(pct, pct + SMOOTH_HALF_INTERVAL, st.y);
}
float computeAmp(float time_factor) {
  return SIN_AMP_MAX*(sin(iTime*time_factor*SIN_AMP_TIME_AMP)/2.0 + 0.5);
}
float posSin(float x) {
  return (sin(x)/2.0 + 0.5);
}
void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
  vec2 st = vec2(fragCoord.x /iResolution.x, fragCoord.y/iResolution.y);
  st = (st - 0.5) * 2.0;
  float oTheta = atan(st.y, st.x);
  float r = length(st);
  float theta = mod(oTheta + iTime*MOD_TIME_AMP, PI_DIV) - HALF_PI_DIV;
  float theta2 = mod(oTheta - THIRD_PI_DIV + iTime*MOD_TIME_AMP*2.0/3.0, PI_DIV) - HALF_PI_DIV;
  float theta3 = mod(oTheta - 2.0*THIRD_PI_DIV + iTime*MOD_TIME_AMP/3.0, PI_DIV) - HALF_PI_DIV;
  float freq = SIN_FREQ_MAX*posSin(iTime*SIN_FREQ_TIME_AMP);
  float ampR = computeAmp(1.0/3.0);
  float ampG = computeAmp(2.0/3.0);
  float ampB = computeAmp(1.0);
  float polarPct = plot(ampR*sin(r*freq - iTime*SIN_TIME_AMP), vec2(theta));
  float polarPct2 = plot(ampG*sin(r*freq - iTime*SIN_TIME_AMP/3.0), vec2(theta2));
  float polarPct3 = plot(ampB*sin(r*freq - iTime*SIN_TIME_AMP*2.0/3.0), vec2(theta3));
  vec3 color = vec3(polarPct, polarPct2, polarPct3);
  fragColor = vec4(color, 1.0);
}
