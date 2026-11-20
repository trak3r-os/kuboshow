// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a color gradient based on the position and time using sin functions and smoothstep.
#define PI 3.14159265359
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord.xy-.5*iResolution.xy)/iResolution.y;
	vec3 c = vec3(0.);
    float t = iTime;
    float r = length(uv);
    float a = atan(uv.x, uv.y);
    c.r = smoothstep(0., 1., sin((a+.1)*5.+r*sin(10.*r+t*3.)*5.-(t*4.))+sin(a*2.));
    c.g = smoothstep(0., 1., sin((a+.2)*5.+r*sin(10.*r+t*3.)*6.-(t*4.))+sin(a*2.));
    c.b = smoothstep(0., 1., sin((a+.3)*5.+r*sin(10.*r+t*3.)*7.-(t*4.))+sin(a*2.));
    fragColor = vec4(c, 1.);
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
