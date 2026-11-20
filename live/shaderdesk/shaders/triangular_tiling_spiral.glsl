// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a repeating pattern of primitive cells and lattices using triangular tiling and cosine-based color gradients.
vec3 rgb(float r, float g, float b) {
	return vec3(r / 255.0, g / 255.0, b / 255.0);
}
vec2 lattice(vec2 axisY, vec2 axisX, vec2 uv)
{
    float a = axisX.x;
    float b = axisY.x;
    float c = axisX.y;
    float d = axisY.y;
    mat2 adj = mat2(d,-c, -b,a);
    mat2 inverse = (1./(a*d - b*c))*adj;
    return inverse*uv;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    uv -= .5;
    uv *= 25.;
    vec2 x = vec2(1.,1.);
    vec2 y = mix(vec2(-1.,1.), vec2(1.,2.), cos(iTime/4.));
    vec2 cell = lattice(y,x,uv);
    vec4 c1 = vec4(cos(fract(cell)), cos(iTime), 1.0);
    vec4 c2 = vec4(sin(fract(cell.x)), cos(iTime * floor(cell.yx)), 1.0);
    fragColor = mix(c2, c1, cos(iTime));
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
