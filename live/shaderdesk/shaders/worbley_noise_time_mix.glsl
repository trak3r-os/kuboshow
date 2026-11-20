// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that applies Worbley Noise texture to the image with time-varying pixel color and mixes it with background and foreground colors using Perlin noise.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 pos = fragCoord/iResolution.xy;
    vec2 uv = fragCoord/iResolution.xy;
	pos -= .5;
    pos.x *= iResolution.x/iResolution.y;
    uv -= .5;
    uv.x *= iResolution.x/iResolution.y;
    float t = iTime;
    float t2 = t*0.2;
    mat2 r1 = mat2(1.0, 2.0,
                   0.1, 0.0);
    mat2 r2 = mat2(2.0, 0.0,
                   0.0, 2.0);
    mat2 r3 = mat2(cos(t2), -sin(t2),
                   sin(t2), cos(t2));
    mat2 r4 = mat2(sin(t2), -cos(t2),
                   cos(t2), sin(t2));
    pos.y *= 3.0;
    pos.xy *= 1.5;
    pos.xy = pos.xy * r3;
    pos.xy += pos.xy * r2;
    float f = cos(sin(pos.x * 0.5 + t) * pos.y * 0.5 + t);
    pos.xy += pos.xy * -r4;
    pos.xy += pos.xy * r1;
    float f1 = sin(cos(pos.x * 0.5 + t) * pos.y * 0.5 + t);
    float rd = length(uv);
    vec3 colr = vec3(f);
    vec3 colb = vec3(f1);
    vec3 col = vec3((f - f1) + f);
    vec3 green = vec3(0.2, 1.0, 0.0);
    vec3 green1 = vec3(length(uv), 0.0, 0.0);
    vec3 green2 = green + green1;
    vec3 col2 = col * green2;
    vec3 bg = vec3(rd, 1.0, 0.0);
    vec3 fg = vec3(rd - 0.6, 1.0 - rd, 0.0);
    vec3 col3 = mix(bg, fg, col);
    fragColor = vec4(col3, 1.0);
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
