// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Invsize
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a quasiperiodic pattern using regularly rotated waves of the same period.
const float PI      = 3.14159265359;
#define INVSIZE (0.3 * (0.2 + 1.6 * mando1))
const int   WAVES   = 4;  
const float DA      = 1.0 / float(WAVES);
float square(float s) { return s * s; }
vec3 rainbowGradient(float t) {
	vec3 c = 1.0 - pow(abs(vec3(t) - vec3(0.65, 0.5, 0.2)) * vec3(3.0, 3.0, 5.0), vec3(1.5, 1.3, 1.7));
	c.r = max((0.15 - square(abs(t - 0.04) * 5.0)), c.r);
	c.g = (t < 0.5) ? smoothstep(0.04, 0.45, t) : c.g;
	return clamp(c, 0.0, 1.0);
}
float angledWave( in vec2 fragCoord, in float a )
{
    float angle = a * PI;
    float phi = sin( angle ) * fragCoord.x + cos( angle ) * fragCoord.y;
    return 0.5 + 0.5*sin( phi * INVSIZE );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float amp = 0.0;
    for( int w = 0; w < WAVES; ++w )
    {
		amp += angledWave( fragCoord, float(w) * DA );
    }
	fragColor = vec4( rainbowGradient( amp * DA ), 1.0 );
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
