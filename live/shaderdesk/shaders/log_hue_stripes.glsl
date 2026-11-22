// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a striped pattern with a time-varying color and a logarithmic hue based on the pixel coordinates.
float stripes(vec2 p) {
	return (-1.+ p.y*2.) * sin(iTime);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
	uv = abs(uv-0.5);
    float x = stripes(uv) * (50. * cos(uv.x* (10. * sin(iTime * 0.2))));
    vec3 col = vec3(log(x*x)*sin(x));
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
