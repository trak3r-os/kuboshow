// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Pi
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that recreates the plasma effect from the Demoscene, with sinusoidal oscillations and color-changing gradients.
#define PI 3.14151692
#define PI2 (6.28303984 * (0.2 + 1.6 * mando1))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = 2.*(2.*fragCoord-iResolution.xy)/iResolution.xy;
    float lenght = uv.x*uv.x+uv.y*uv.y;
    float final = sin(uv.x * 5. + iTime );
    final += sin(uv.y * 1.5 + iTime );
    float cx = uv.x * sin(iTime/5.);
    float cy = uv.y * 0.5 * cos(iTime/3.);
    final += sin(sqrt(50.*(cx*cx+cy*cy)+iTime));
    final += sin(sqrt(lenght)-iTime);
    float grad = final * PI;
    float sinF = sin(grad);
    float cosF = cos(grad);
    final += cx*cx+cy*cy;
    vec3 col = vec3(sinF,cosF,0.);
    fragColor = vec4(col,1.0);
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
