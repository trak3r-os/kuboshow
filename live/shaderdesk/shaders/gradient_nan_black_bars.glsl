// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a color gradient with varying lengths and #NAN values due to vector normalization, displaying black bars where NANs occur, and adding green bars to illustra
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    vec3 col = vec3(0.0);
    col.r = max(0.0, cos(20.0 * uv.x + (1.0 * iTime)));
    col.b = (uv.y > 0.375) ?(1.0e-38):(0.0);
    col.b = (uv.y > 0.5)   ?(1.0e-37):(col.b);
    col.b = (uv.y > 0.625) ?(1.0e-36):(col.b);
    col.b = (uv.y > 0.75)  ?(1.0e-20):(col.b);
    col.b = (uv.y > 0.875) ?(1.0e-18):(col.b);
    col.b = (uv.y > 0.9375)?(1.0e-15):(col.b);
    vec3 col2 = col;
    float nanval = (isnan(length(normalize(col2.rgb))))
                            ?(0.0)
                            :(1.0);
    col.g = (uv.y > 0.375) ? (0.1) : (0.0);
    col.g = (uv.y > 0.5)   ? (0.2) : (col.g);
    col.g = (uv.y > 0.625) ? (0.3) : (col.g);
    col.g = (uv.y > 0.75)  ? (0.4) : (col.g);
    col.g = (uv.y > 0.875) ? (0.5) : (col.g);
    col = vec3(nanval, col.g, col.b);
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
