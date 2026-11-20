// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates an incrementally spaced tiling pattern by adjusting the tile dimensions in both axes proportional to a sequence, such as 1, 2, 3, 4, and mapping pixel coord
float mlength(vec2 a) { return max(abs(a.x), abs(a.y)); }
void mainImage_orig( out vec4 O, in vec2 px )
{
    vec2 res = iResolution.xy;
    float k = 1. / res.y;
    vec2 uv = px / res.y;
    float t = iTime;
    float t1 = min(20., t);
    float t2 = min(20., max(0., t - 20.));
    float t3 = max(0., t - 40.);
    float sc = 4. + t1 * t1;
    uv *= sc;
    uv   += 2. * t2 * t2;
    uv.x += 2. * t3 * t3;
    vec2 dim = floor(0.5 + 0.5 * sqrt(1. + 8. * uv));
    vec2 a = 0.5 * dim * (dim - 1.);
    float md = min(dim.x, dim.y);
    uv = (uv - a - .5 * dim) / md;
    float ksc = sc * k / md;
    float s = smoothstep(-ksc, ksc, 0.1 - length(uv));
    vec3 col = 0.4 * s + vec3(uv, 0) + 0.5;
    col *= 0.2 + 0.8 * smoothstep(-ksc, ksc, 0.5 - mlength(uv));
    O = vec4(col, 1.0);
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
