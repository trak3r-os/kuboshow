// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Scale
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a fractal forest of hanging vines using bitwise operations and color selection formula.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float scale = 0.2 * (0.2 + 1.6 * mando1);
    float trans = iTime * 25.0;
    vec2 coord = (scale * fragCoord) + vec2(trans,0.0);
    int val = ((int(coord.x) & int(coord.y)) % 3);
    float result = 0.0;
    vec3 col = vec3(0.0);
    for(int i = 0; i < 6; i++){
        coord.y -= (3.0-result);
        coord = coord/(2.0);
        result = ((result + float(val = ((int(coord.x-coord.y) & int(coord.y+coord.x*2.0)) % 3)))/(2.0));
        col.x = (result*2.0+col.z)/3.0;
        col = col.yzx;
    }
    fragColor = vec4((col/2.0),0.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
