// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that recreates the Amiga Boing Ball demo in high resolution using the GLSL language and features a triangular pattern with adjusted colors based on the position of the pixel on the screen.
float tri(float x) { return min(fract(x), 1. - fract(x)) * 4. - 1.; }
bool grid(vec2 p, float l, float h)
{
    return (fract(p.x * 10.) < .1 || fract(p.y * 10.) < .1) && abs(p.x - .025) < 1.25 && p.y > l && p.y < h;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 pos = (2. * fragCoord.xy - iResolution.xy ) / min(iResolution.x, iResolution.y) + vec2(.0, .4);
    vec4 col = vec4(.5);
    float x = tri(iTime * .1) * 2.6;
    vec2 s = 2. * pos - vec2(x, 1.5 * abs(sin(iTime * 1.7)));
    if (length(s) < .85)
    {
        col = vec4(1.0, .0, 0., .0);
        s = s * mat2(.96, -.28, .28, .96) / sin(1.85 - length(s.xy)*1.4) + vec2(1. * x, 0.);
        if (fract(s.x * 1.2) < .5 ^^ fract(s.y * 1.2) < 0.5) col += 1.1;
    }
    else
    {
        if (grid(pos, -.3, 1.205)) col.g = 0.;
        pos = vec2(pos.x, 1.) / pos.y * -.3;
        if (grid(pos, .7, 1.)) col.g = 0.;
        if (length(s - vec2(.4, .1)) < .85) col /= 2.;
    }
	fragColor = vec4(col.rgb,1.0);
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
