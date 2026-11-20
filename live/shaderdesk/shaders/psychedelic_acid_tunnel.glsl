// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a psychedelic acid tunnel effect with a sinusoidal gradient and logarithmic radius calculation.
#define time (iTime*.9)
vec4 gradient(float f)
{
    vec4 c = vec4(0);
	f = mod(f, 1.5);
    for (int i = 0; i < 3; ++i)
        c[i] = pow(.5 + .5 * sin(2.0 * (f +  .2*float(i))), 10.0);
    return c;
}
float offset(float th)
{
    return .5*sin(25.*th)*sin(time);
}
vec4 tunnel(float th, float radius)
{
	return gradient(offset(th + .25*time) + 3.*log(3.*radius) - time);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 p = -1.0 + 2.0 * fragCoord.xy / iResolution.xy;
    p.x *= iResolution.x/iResolution.y;
	fragColor = tunnel(atan(p.y, p.x), 2.0 * length(p));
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
