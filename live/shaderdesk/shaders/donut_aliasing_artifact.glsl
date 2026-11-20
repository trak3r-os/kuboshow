// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a donut-shaped aliasing artifact effect based on the time and screen resolution.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv;
    uv = vec2(0, 0.5 * 3.14159) + (vec2(0, iResolution.y / 2.0) - fragCoord.xy) / (iResolution.x / 3.14159 / 2.0);
    float r = 0.0 / 4.0 ;
    mat2 rot = mat2(cos(r), -sin(r), sin(r), cos(r));
    uv = uv * rot;
    float value = sin(uv.x) * sin(uv.y) * iTime * 6.0;
    float color = sin(value) * 3.0;
    float low = abs(color);
    float med = abs(color) - 1.0;
    float high = abs(color) - 2.0;
    if(color > 0.0) {
	  fragColor = vec4(med, high, high,1.0);
    } else {
      fragColor = vec4(high, high, med,1.0);
    }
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
