// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a spiral pattern with a squiggly shape and changes color based on the time and position of the fragment in the image.
float PI = 3.14159;
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord - .5 * iResolution.xy) / iResolution.y;
    float l = length(uv) * 2. * PI;
    float th = atan(uv.y, uv.x);
    float cycles = 5.;
    float ft = 4. * sin(iTime * 0.7);
    float p = 0.1 + 3. * 0.5 * (1. + sin(iTime * 1.));
    float _int = 1. + 10. * 0.5 * (1. + sin(iTime * 0.2));
    float fth = pow(0.5 * (1. + sin(th * cycles + iTime + sin(l * 3.) * ft)), p);
    fth = fth * pow(0.5 * (1. + sin(length(uv) * 2. * PI * _int + iTime * 3.)), 1.);
    vec3 col = vec3(fth * 1.0, fth * 0.9, fth * 0.8);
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
