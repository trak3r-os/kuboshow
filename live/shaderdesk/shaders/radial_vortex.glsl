// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Spin Amp
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A radial vortex shader that demonstrates the use of smoothstep() and a simple vignette effect based on distance from the center.
#define PI     3.14159265358
#define TWO_PI 6.28318530718
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float time = iTime * 1.;									
    vec2 uv = (2. * fragCoord - iResolution.xy) / iResolution.y;	
    float rads = atan(uv.x, uv.y);                   				
	float dist = length(uv);										
    float spinAmp = 4. * (0.2 + 1.6 * mando1);
    float spinFreq = 2. + sin(time) * 0.5;							
    rads += sin(time + dist * spinFreq) * spinAmp;					
    float radialStripes = 10.;										
    float col = 0.5 + 0.5 * sin(rads * radialStripes);				
	col = smoothstep(0.5,0.6, col);									
    col -= dist / 2.;												
    fragColor = vec4(vec3(col), 1.);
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
