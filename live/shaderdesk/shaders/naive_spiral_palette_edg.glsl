// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Scale
// Mando: 2 = Angle Scale
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a naive spiral pattern with a color palette and edge detection based on the distance from the center.
#define PI 3.1415926538
float getEdgeFactor (float x, float lineWidth) {
    float halfWidth = lineWidth * 0.5;
    float minDist = 0.0;
    if (x > halfWidth && x < (1.0 - halfWidth)) {
        return 0.0;
    }
    minDist = min(abs(halfWidth - x), abs(1.0 - halfWidth - x));
    return clamp((minDist) / halfWidth, 0.0, 1.0);
}
vec3[5] palette = vec3[](
    vec3(1., 22., 39.) / 255.0,
    vec3(253., 255., 252.) / 255.,
    vec3(46., 196., 182.) / 255.,
    vec3(231., 29., 54.) / 255.,
    vec3(255., 159., 28.) / 255.
);
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float scale = 2.3 * (0.2 + 1.6 * mando1);
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float angleScale = 2.0 * (0.2 + 1.6 * mando2);
    float nCols = 4.0;
    float direction = -1.0;
    float angle = PI * 2.0 + atan(uv.y, uv.x) / PI * angleScale;
    vec2 scaledUV = scale * uv;
    float dist = distance(scaledUV, vec2(0.0, 0.0));
    float distFloor = floor(dist + angle + iTime * direction);
    float distFract = fract(dist + angle + iTime * direction);
    int paletteIndex = int(mod(distFloor, nCols));
    vec3 background = palette[paletteIndex];
    float edgeFactor = getEdgeFactor(distFract, 0.04);
    vec3 edgeColour = palette[4];
    fragColor = vec4(mix(background, edgeColour, edgeFactor), 1.0);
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
