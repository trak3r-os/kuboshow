// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a dynamic plasma effect with sinusoidal waves and gradually changing colors.
#define PI 3.14159265358979323846264338327950
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 p = vec2(fragCoord.xy / iResolution.xy);
	vec2 r =  2.0*vec2(fragCoord.xy - 0.5*iResolution.xy)/iResolution.y;
	float t = iTime;
    r = r * 8.0;
    float v1 = sin(r.x +t);
    float v2 = sin(r.y +t);
    float v3 = sin(r.x+r.y +t);
    float v4 = sin(length(r) +1.7*t);
	float v = v1+v2+v3+v4;
	vec3 ret;
	if (p.x < 1./10.) {
		ret = vec3(v1);
	}
	else if (p.x < 2./10.) {
		ret = vec3(v2);
	}
	else if (p.x < 3./10.) {
		ret = vec3(v3);
	}
	else if (p.x < 4./10.) {
		ret = vec3(v4);
	}
	else if (p.x < 5./10.) {
		ret = vec3(v);
	}
	else if (p.x < 6./10.) {
		ret = vec3(sin(2.*v));
	}
	else if (p.x < 10./10.) {
		v *= 1.0;
		ret = vec3(sin(v), sin(v+0.5*PI), sin(v+1.0*PI));
	}
	ret = 0.5 + 0.5*ret;
    vec3 pixel = ret;
    fragColor = vec4(pixel, 1.);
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
