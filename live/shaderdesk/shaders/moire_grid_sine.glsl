// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a Moiré pattern using a grid and sine function.
vec3 cgrid(vec2 dc)
{
 	vec2 sc = vec2(cos(dc.x * 50.0),sin(dc.y * 50.0));
    float r = sin(sc.x * sc.y);
    float a = cos(iTime * 0.5) - 0.5;
    return vec3(r,r+a,r*a);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float aspect = iResolution.x/iResolution.y;
    vec2 pos = vec2(uv-vec2(0.5));
    pos.x *= aspect;
    float t = iTime * 0.33;
    float s = sin(length(pos));
    mat2 m = mat2(cos(t),-sin(t),sin(t),cos(t));
    mat2 sm = mat2(0.99,0.0,0.0,0.99);
    vec3 col = cgrid(pos);
    pos = pos * m;
    pos = pos * sm;
    vec3 col2 = cgrid(pos);
    col = mix(col, col2,0.5);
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
