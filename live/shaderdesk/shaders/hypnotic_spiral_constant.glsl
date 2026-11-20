// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Scale
// Mando: 2 = Speed
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A hypnotic spiral shader with constant increment and adjustable scale for strong optical illusion.
#define SCALE (60.0 * (0.2 + 1.6 * mando1))
#define SPEED (1.0 * (0.2 + 1.6 * mando2))
float getColorComponent(float dist, float angle, float scaleIncrement) {
    return sin(dist * (SCALE + scaleIncrement) + angle - (iTime * SPEED));
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord) {
    vec2 delta = (fragCoord -.5 * iResolution.xy) / iResolution.y;
    float dist = length(delta),
    angle = atan(delta.x, delta.y);
    fragColor = vec4(
        getColorComponent(dist, angle, 0.0),
        getColorComponent(dist, angle, 1.0),
        getColorComponent(dist, angle, 2.0),
        1.0
    );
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
