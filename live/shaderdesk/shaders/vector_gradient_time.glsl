// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that applies a vector-based color gradient to the image based on normalized pixel coordinates and time.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    uv *= 30.0;
    vec3 a = 0.5 * sin(iTime + uv.xxx);
 	vec3 b = 0.5 * sin(iTime + uv.yyy);
    vec3 c = 0.5 * sin(iTime + uv.xyy);
    vec3 e = 0.5 * sin(iTime + uv.yxx);
	vec3 d = 0.5 * sin(iTime + uv.xxy);
    vec3 g = 0.5 * sin(iTime + uv.yyx);
    vec3 f = 0.5 * sin(iTime + uv.yxy);
    vec3 h = 0.5 * sin(iTime + uv.xyx);
    fragColor = vec4(2.0*c-2.0*e,1.0);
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
