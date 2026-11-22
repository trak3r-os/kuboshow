// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates a sunset on a dithering ocean using fractional pixel position offset for image sampling.
float circle(vec2 uv, vec2 center, float max, float min)
{
    return smoothstep(max, min, length(uv - center));
}
vec3 tex(vec2 uv)
{
    vec3 color = vec3(0.1, 0.8, 0.8);
    vec3 col = color * circle(uv, vec2(0.), 0.4, 0.39);
    col = mix(col, vec3(1.) - color, circle(uv, vec2(0., 0.3), 0.5, 0.49));
    col = mix(col, vec3(0., 0., 0.), smoothstep(0.3, 0.31, uv.y));
    return col;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord-0.5*iResolution.xy)/iResolution.y;
    vec2 pixel = floor( uv * 200. );
    vec2 frac = fract( uv * 190. - 0.01);
    vec3 col = tex(uv + uv * frac * 20.);
    vec3 top = vec3(0.07, 0.05, 0.1);
    vec3 bottom = vec3(0.95, 0.2, uv.y + 0.5);
    if(col.r < 0.1 && col.g < 0.1 && col.b < 0.1){
    	col += mix(top, bottom, 0.5);
        col -= vec3 (smoothstep(0.01, -0.01, uv.y)) * 0.4;
        col += vec3 (0., 0., smoothstep(0.01, -0.01, uv.y)) * 0.4;
    }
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
