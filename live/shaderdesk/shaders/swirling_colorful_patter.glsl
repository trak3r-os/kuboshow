// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a swirling, colorful pattern with a circular motion and time-varying colors
vec3 hsv2rgb(vec3 c)
{
    vec3 rgb = clamp(abs(mod(c.x * 6. + vec3(0,4,2),6.)-3.)-1.,0.,1.);
    return c.z * mix(vec3(1), rgb, c.y);
}
float circle(vec2 uv, vec2 c, float r)
{
    return step(length(uv-c),r);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord-iResolution.xy*.5)/iResolution.y;
    uv *= 30.;
    vec2 i = floor(uv);
    i.y += sin(i.x*.2+iTime)*5.;
    vec2 f = fract(uv+vec2(0,sin(i.x*.4+iTime)*2.));
    float pct = circle(f,vec2(.5),sin(length(i)+iTime));
    vec3 col = hsv2rgb(vec3(i.x*.05+iTime*.27,sin((i.y*5.+sin(-iTime+i.x*.7)*3.)*.08+iTime)*.5+.5,1)) * pct;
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
