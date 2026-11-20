// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates random colors within a grid-like pattern based on the time and sinusoidal oscillation.
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    float GRID_SIZE = .01 - .2*sin(iTime*0.03)-10.*0.2-40.;
    float q = GRID_SIZE*sin(iTime*0.03);
    vec2 resolution = iResolution.xy+sin(iTime)*q/0.2;
    vec2 cellSize = resolution / GRID_SIZE;
    vec2 cellIndex = floor(fragCoord/ cellSize);
    int randomOrder = int(mod(float(cellIndex.y * GRID_SIZE + cellIndex.x) * 345.0, GRID_SIZE * GRID_SIZE));
    vec2 randomCellIndex = vec2(mod(float(randomOrder), GRID_SIZE), floor(float(randomOrder) / GRID_SIZE));
    vec2 offset = (randomCellIndex - cellIndex) * cellSize*sin(q);
    vec2 uv = (fragCoord + offset) / resolution;
    fragColor = vec4(offset, uv);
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
