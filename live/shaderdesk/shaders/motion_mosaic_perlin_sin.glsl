// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a motion mosaic effect using Perlin noise and sinusoidal functions
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 st = fragCoord/iResolution.xy;
    vec2 fSt = st* 20.;
    float p = 0.;
    p += cos(fSt.x * 3.45 + iTime * 2.4);
    p += cos(fSt.x * 1.45 + iTime * .4);
    p += cos(fSt.x * .45 + iTime * -.2);
    p*=0.168;
    float velocity = 1.;
    float circle = length(fract(fSt)-0.5);
    float effect = step(circle, sin(fSt.y+fSt.x-iTime * velocity)*p);
    effect += step(effect, sin(fSt.y+fSt.x-(iTime-3.260) * velocity)*p);
   vec3 color = vec3(effect)*vec3(0.825,5.000,0.390);
   color = mix(color, vec3(0.), step(0.5, length(st-0.5)));
    fragColor = vec4(color,1.0);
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
