// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Zoom
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a portal effect with sinusoidal waves and color gradation based on the time value.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float zoom = 0.1 * (0.2 + 1.6 * mando1);
	vec2 uv = zoom * (fragCoord.xy - iResolution.xy / 2.0);
    float t = pow(iTime, 0.5);
    float x = uv.x;
    float y = uv.y;
    float m = 2. * sin(t / 4.);
    float n = 2. * sin(t / 9.);
    float i = t;
    float j = t;
    float value = (
       i * sin(m*x) * sin(n*y) + j * sin(n*x) * sin(m*y)
    );
    float color = sin(value) * 3.0;
    if(color > 0.0) {
      fragColor = color - vec4(0,1.5,2,0);
    } else {
      fragColor = -color - vec4(1,1.5,0,0);
    }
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
