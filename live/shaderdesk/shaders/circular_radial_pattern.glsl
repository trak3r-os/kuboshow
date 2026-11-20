// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates circular patterns and radial coordinates with varying colors, inspired by the Circlic 1 artwork.
void mainImage_orig(out vec4 c, in vec2 i) {
  vec2 r = iResolution.xy/3.;
  i = mod(i,r);
  float t = iTime;
  vec2 n = (i/r.y-vec2(r.x/r.y,1.)*0.5)*3.;
  vec2 p = vec2(sqrt(pow(n.x,2.)+pow(n.y,2.)), atan(n.y/n.x));
  float a = p.y*cos(t/1.4);
  float d = cos(t/1.3)*.1/pow(1.-p.x,2.);
  c = vec4(d+sin(t/1.5)-cos(t/1.6),d+2.*a*sin(t),d-a*cos(t/1.2),1.);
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
