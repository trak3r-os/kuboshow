// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that rotates a 2D vector by an angle and outputs a time-varying pixel color based on the cosine and sine functions.
#define PI 3.14159265359
#define TWO_PI 6.28318530718
vec2 rotate (vec2 v, float a ){
	float s = sin(a);
    float c = cos(a);
    mat2 m = mat2(c, -s, s,c);
    return m * v;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
	vec2 q = uv - vec2(.5, .5);
	uv.x *= iResolution.x/iResolution.y;
    if (mod(iTime, 2.0) >= 1.0) {
        uv = uv *2.-1.7;
    	uv.xy /= .1;
    } else {
        uv = uv *2.-1.7;
    	uv.xy /= -.1;
    }
	vec3 col = .2+ sin(0.1 + tan(iTime)*cos(iTime+uv.y-abs(uv.x)+vec3(0,2,4))-vec3(q, .5));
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
