// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Cell Width
// Mando: 2 = Line Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a circular pattern with an oscillating radius and smooth edges, rotates the pixel position, and applies a square and grid overlay.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec4 color = vec4(1.0 ,0.5, 1.0, 0.5);
    color.r = 0.0;
    color.bg = vec2(0.0, 0.5);
	vec2 pixel = fragCoord.xy / iResolution.xy;
    pixel = (pixel - 0.5) * 2.0;
    pixel.x *= iResolution.x / iResolution.y;
    color.gr = pixel.xy;
    color.b = 1.0;
    float time = iTime;
    float anim = sin(time) * 0.5 + 0.5;
    float radius = 0.5 * anim * 0.5 +0.5;
    float circle = step(length(pixel), radius);
    float smoothCircle = 1.0 - smoothstep(radius, radius + 0.2, length(pixel));
    float angle = atan(pixel.y, pixel.x);
    float dist = length(pixel);
    angle += time;
	angle *= dist;
    pixel = vec2(cos(angle), sin(angle)) * dist;
    float square = step(abs(pixel.x), radius) * step(abs(pixel.y), radius);
    color.rgb *= square;
    float lineSize = 0.02 * (0.2 + 1.6 * mando2);
    float cellWidth = 0.2 * (0.2 + 1.6 * mando1);
    float grid = step(cellWidth - lineSize, mod(pixel.x, cellWidth));
    grid += step(cellWidth - lineSize, mod(pixel.y, cellWidth));
    color.rgb *= grid;
	fragColor = color;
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
