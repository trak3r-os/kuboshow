// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a colorful tunnel with dynamically changing colors based on time and position
vec3 palette(float t) {
    vec3 a = vec3(0.600,0.827,1.000);
    vec3 b = vec3(0.502,1.000,1.000);
    vec3 c = vec3(0.200,0.800,1.000);
    vec3 d = vec3(-0.422, 0.638, -0.252);
    return a + b * cos(6.28318*(c*t+d));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (2.* fragCoord - iResolution.xy) / iResolution.y;
    vec3 col = vec3(0.);
    float d;
    float t=iTime;
    float c=iTime*6.0;
    vec2 pos=vec2(0.5*sin(t),0.5*cos(t));
    d   = length(uv+pos)-0.15;
    d   = length(uv+pos);
    d   = 5. / d;
    col = palette(iTime + d/5.);
    col *= abs(sin(10.*d + c));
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
