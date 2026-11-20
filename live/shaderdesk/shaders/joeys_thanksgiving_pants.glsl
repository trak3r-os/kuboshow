// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Scale
// Mando: 2 = Red Chance
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that recreates the pattern of "Joey's Thanksgiving Pants" by selecting a random greyscale for each row, ensuring no repeated neighbours.
vec2 hash21(float p)
{
    vec3 p3 = fract(vec3(p) * vec3(.1031, .1030, .0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx+p3.yz)*p3.zy);
}
const float greyscales[16] = float[16]
    (1./3., 2./3.,
     0./3., 0./3.,
     2./3., 3./3.,
     1./3., 1./3.,
     3./3., 0./3.,
     2./3., 2./3.,
     0./3., 1./3.,
     3./3., 3./3.);
#define scale (4.0 * (0.2 + 1.6 * mando1))
#define red_chance (0.3 * (0.2 + 1.6 * mando2))
vec4 get_row_colour(float row)
{
    vec2 rand = hash21(row);
    row = mod(row, 8.0);
    float grey = greyscales[int((row * 2.0) + step(rand.x, 0.5))];
    float is_red = mod(row, 2.0) * step(rand.y, red_chance);
    return vec4(max(is_red, grey), vec2(min(1.0 - is_red, grey)), 1.0);
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 R = iResolution.xy, U = ((scale * fragCoord.xy) - R) / min(R.x, R.y) - 0.5;
    float pix = scale / min(R.x, R.y);
    U.y += iTime;
    vec2 UF = abs(fract(U) - 0.5);
    float c = smoothstep(-pix, pix, length(UF) - 0.5);
    UF = 0.5 - UF;
    c += 1.0 - smoothstep(-pix, pix, length(UF) - 0.5);
    c *= sign(fract(U.y) - 0.5);
    c += floor(U.y) * 4.0;
    fragColor = mix(get_row_colour(floor(c)), get_row_colour(ceil(c)), fract(c));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando3 - 0.5) * 2.0);
    p = p / z;
    float a = (mando4 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    mainImage_orig(fragColor, p + c0);
}
