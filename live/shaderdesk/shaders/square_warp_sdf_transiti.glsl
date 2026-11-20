// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that warps a square using a signed distance function, creating a smooth transition between the warped and original shapes.
vec3 palette( in float t ) {
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.);
    vec3 d = vec3(0.30, 0.20, 0.20);
    return a + b*cos( 6.28318*(c*t+d) );
}
float sdBox( in vec2 p, in vec2 b )
{
    vec2 d = abs(p)-b;
    return length(max(d,0.0)) + min(max(d.x,d.y),0.0);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord * 2. - iResolution.xy) / iResolution.y;
    float d0 = length(uv);
    float d = length(uv);
    float box = smoothstep(.01,
                            (d * 3.),
                            sdBox(vec2(uv.x + (cos((iTime + (d0 / 3.)) * .8) / 4.),
                                       uv.y + (sin((iTime + (d0 / 3.)) * .8) / 4.)),
                                  vec2(.1, .1)));
    vec3 paletteCol = palette(box * 5.);
    box = 0.02 / box;
    box = fract(box * 8. * (sin(iTime * .5) + 2.));
    vec3 col = vec3(box);
    paletteCol = fract(paletteCol * (sin(iTime * .5) + 2.));
    col *= paletteCol * 1.5;
    fragColor = vec4(col, 1.);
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
