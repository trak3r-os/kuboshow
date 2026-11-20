// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a tunnel effect with bananas added by Del.
vec4 Banana(vec2 p)
{
    const vec4 col1 = vec4(0.0,.1,.0,1.0);
    const vec4 col2 = vec4(0.9,0.8,0.5,1.0);
    vec2 uv = p.xy;
    vec2 d = uv*(3.0);
    d.x *= 5.0;
    d.y *= 1.8;
    d.x += sin(d.y + iTime*0.2)*1.2;
    d.y += sin(d.x + iTime*0.2)*1.2;
    float v1=length(0.5-fract(d.xy))+0.40;
    return mix(col2,col1,v1*v1*v1*v1)*1.5;
}
void mainImage_orig( out vec4 f, vec2 g )
{
    f.xyz = iResolution;
	g = (g+g-f.xz)/f.y;
    float t = iTime * .25;
    g.y -= 0.28;
    float a = atan(g.x,g.y)/1.27;
    float d = max(max(abs(g.x),abs(g.y)), min(abs(g.x)+g.y, length(g)));
    vec2 k = vec2(a,1.5/d + t);
    f = Banana(k.xy*0.25)*clamp(d,0.0,1.0);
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
