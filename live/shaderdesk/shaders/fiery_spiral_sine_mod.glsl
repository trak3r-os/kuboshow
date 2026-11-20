// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a fiery spiral pattern using sine and mod functions to create a colorful, swirling effect based on the radius of the image.
#define PI 3.141592653589793
#define TAU 6.283185307179586
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 p = 2.0*(0.5 * iResolution.xy - fragCoord.xy) / iResolution.xx;
	float angle = atan(p.y, p.x);
	float turn = (angle + PI) / TAU;
	float radius = sqrt(p.x*p.x + p.y*p.y);
	float rotation = 0.04 * TAU * iTime;
	float turn_1 = turn + rotation;
	float n_sub = 2.0;
	float turn_sub = mod(float(n_sub) * turn_1, float(n_sub));
	float k_sine = 0.1 * sin(3.0 * iTime);
	float sine = k_sine * sin(50.0 * (pow(radius, 0.1) - 0.4 * iTime));
	float turn_sine = turn_sub + sine;
	int n_colors = 5;
	int i_turn = int(mod(float(n_colors) * turn_sine, float(n_colors)));
	int i_radius = int(1.5/pow(radius*0.5, 0.6) + 5.0 * iTime);
	int i_color = int(mod(float(i_turn + i_radius), float(n_colors)));
	vec3 color;
	if(i_color == 0) {
		color = vec3(1.0, 1.0, 1.0);
	} else if(i_color == 1) {
		color = vec3(0.0, 0.0, 0.0);
	} else if(i_color == 2) {
		color = vec3(1.0, 0.0, 0.0);
	} else if(i_color == 3) {
		color = vec3(1.0, 0.5, 0.0);
	} else if(i_color == 4) {
		color = vec3(1.0, 1.0, 0.0);
	}
	color *= pow(radius, 0.5)*1.0;
	fragColor = vec4(color, 1.0);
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
