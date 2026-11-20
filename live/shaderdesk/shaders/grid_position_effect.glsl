// Mando: 1 = Speed
// Mando: 2 = Grid
// Mando: 3 = Strips
// Mando: 4 = Anti
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a grid-like texture with an interesting effect based on the position of the pixel in the image.
#define GRID (8. * (0.2 + 1.6 * mando2))
#define STRIPS (6. * (0.2 + 1.6 * mando3))
#define SPEED (5. * (0.2 + 1.6 * mando1))
#define ANTI (3. * (0.2 + 1.6 * mando4))
void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = (fragCoord * 2. - iResolution.xy) / iResolution.y;
    vec2 ouv = uv;
    uv = fract(uv * GRID);
    ouv = floor(ouv * GRID) / GRID;
    float r = length(uv - .5) + .5;
    vec3 col = vec3(0.);
    float d = sin(STRIPS * atan(ouv.y, ouv.x) - SPEED * iTime);
    d = (d + 1.) * .5;
    float aw = ANTI * GRID / iResolution.y * .5;
    vec3 stripColor = smoothstep(r - aw, r + aw, 1. - d) * vec3(1., .0, .0);
    vec3 restColor = smoothstep(r - aw, r + aw, d) * vec3(1.);
    col += mix(stripColor, restColor, d);
    fragColor = vec4(pow(col, vec3(.454545)), 1.);
}
