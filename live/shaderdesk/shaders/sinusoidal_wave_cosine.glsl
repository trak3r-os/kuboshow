// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates a sinusoidal wave with a cosine component and modulates the light intensity based on the time parameter.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
	vec4 color = vec4(uv,
                      .5+.5*sin(iTime),
                      1.);
    vec4 color2 = vec4(1. - ((uv.x + uv.y) / 2.),
                       uv,
                       1.);
    vec2 pos = uv*2.-1.;
    color *= abs(1./(sin(pos.y + sin(pos.x + iTime)*.7)*sin(iTime*.5)*20.));
    color += color2 * abs(1./(sin(pos.y + cos(pos.x*.5 + iTime)*.8)*10.));
    fragColor = color;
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
