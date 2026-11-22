// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that converts C# expressions into GLSL and generates raymarchers for CPU-based physics simulations using distance field expressions.
vec3 run(vec2 parameter_pixel, vec2 parameter_resolution, float parameter_time) {
	vec3 temp_0 = vec3(0.1, 0.3, 0.42);
	vec2 temp_1 = parameter_pixel / parameter_resolution;
	vec2 temp_2 = vec2(0.5);
	vec2 temp_3 = temp_1 - temp_2;
	vec2 temp_4 = vec2(3.0, 5.0);
	vec2 temp_5 = vec2(parameter_time);
	vec2 temp_6 = temp_4 + temp_5;
	vec2 temp_7 = sin(temp_6);
	vec2 temp_8 = temp_7 * 0.25;
	float temp_9 = distance(temp_3, temp_8);
	float temp_10 = 1.0 / temp_9;
	float temp_11 = parameter_time * 1.2;
	float temp_12 = temp_11 + 3.0;
	vec2 temp_13 = vec2(temp_12);
	vec2 temp_14 = temp_4 + temp_13;
	vec2 temp_15 = sin(temp_14);
	vec2 temp_16 = temp_15 * 0.25;
	vec2 temp_17 = temp_16 * 0.87;
	float temp_18 = distance(temp_3, temp_17);
	float temp_19 = 1.0 / temp_18;
	float temp_20 = temp_10 + temp_19;
	float temp_21 = parameter_time * 3.0;
	vec2 temp_22 = vec2(temp_21);
	vec2 temp_23 = temp_4 + temp_22;
	vec2 temp_24 = sin(temp_23);
	vec2 temp_25 = temp_24 * 0.25;
	vec2 temp_26 = temp_25 * 1.2;
	float temp_27 = distance(temp_3, temp_26);
	float temp_28 = 1.0 / temp_27;
	float temp_29 = temp_20 + temp_28;
	vec3 temp_30 = temp_0 * temp_29;
	vec3 temp_31 = sin(temp_30);
	return temp_31;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
	fragColor = vec4(run(fragCoord.xy, iResolution.xy, iTime), 1.0);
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
