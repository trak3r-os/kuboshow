// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that rotates the image using a checkerboard pattern and sinusoidal time-based transformations
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    uv -= vec2(0.5, 0.5);
    uv *= mat2(cos(iTime), -sin(iTime), sin(iTime), cos(iTime))
    *mat2(cos(iTime), -sin(iTime), cos(iTime), sin(iTime));
    vec2 uv10 = uv * (10.0 * sin(iTime));
    vec3 col = vec3(0.0);
    float f = mod(floor(uv10.x) + floor(uv10.y), 2.0);
    col = mix(vec3(0.0),vec3(1.0), f);
    col -= vec3(uv.x + uv.y, uv.y, 0.0);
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
