// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a wave effect using polar coordinates and colors.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy*2.-1.;
    uv.x *= iResolution.x/iResolution.y;
    float r = length(vec2(.0)-uv);
    float a = atan(uv.x,uv.y);
    a += smoothstep(r*.1,r+.9,sin((r-a)*6.+iTime))*sin((r+a)*3.+iTime);
    vec3 col = vec3(0.0);
    col.r += smoothstep(.1,.9,abs(sin(a+iTime)));
    col.g += smoothstep(r,r+.1,abs(sin((a+r)*3.+iTime)));
    col.b += smoothstep(.1,r-.1,sin((a+r)*12.+iTime))+smoothstep(.1,r-.1,sin((a-r)*12.+iTime));
	col.rgb += sin((a-r)*12.-iTime-mix(col.r, col.g, (sin(r*10.-iTime))));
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
