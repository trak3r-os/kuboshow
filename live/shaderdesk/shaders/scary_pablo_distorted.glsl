// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates a scary cousin named Pablo by applying a distorted and discolored effect to the image using a combination of trigonometric functions, noise generation, and 
float taxi(vec2 v) { return abs(v.x) + abs(v.y); }
float random (vec2 st) {
    return fract(sin(dot(st.xy,
                         vec2(12.9898,78.233)))*
        43758.5453123);
}
float f (float x) { return 16. * x * x * (1.-x) * (1.-x);}
float func(vec2 uv, float t)
{
vec2 dir = uv - .5;
float b = f(2.5 * (1. + cos(t)));
float d = b *  f(fract(3.5 * length(dir))) + (1.-b) * f(fract(3.5 * taxi(dir)));
d *=8. + 5. * cos(0.5 * t);
float theta = atan(dir.y,dir.x);
float b2 = 0.5 * (1. + cos(0.313 * t));
   return (1.-b2) * (1. - smoothstep(d,-0.9,f(0.3 + 0.05 * cos(0.5 * t))))
   + b2 * step(d,0.3 + 0.05 * cos(0.5 * t));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.y - vec2( 0.375,0.);
      float t2 = 0.1 * iTime;
uv -= 0.5;
    uv = 0.5 + vec2(uv.x * cos(t2) - uv.y * sin(t2),
    uv.x * sin(t2) + uv.y *cos(t2));
     float t = iTime + 0.05 * random(uv);
float b = 0.5 * (1. + cos(.13149 * t));
float col = func(uv,t + 0.115 + 0.015 * b);
float col2 = func(uv,t);
float col3 = func(uv,t - 0.115 - 0.015 * b);
    fragColor = vec4(col,col2,col3,1.0);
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
