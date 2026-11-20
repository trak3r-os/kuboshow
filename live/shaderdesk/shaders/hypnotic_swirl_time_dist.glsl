// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Speed Modifier
// Mando: 2 = Half Phase
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a hypnotic swirling effect with time-based color morphing and dynamic distortion based on device orientation.
#define halfPhase (3.5 * (0.2 + 1.6 * mando2))
#define speed_modifier (1.5 * (0.2 + 1.6 * mando1))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
	float activeTime = iTime * speed_modifier;
	vec3 col;
	float timeMorph = 0.0;
	#ifdef IS_IOS
		vec2 p = -1.0 + 2.0 * fragCoord.xy;
	#else
		vec2 p = -1.0 + 2.0 * fragCoord.xy / iResolution.xy;
	#endif
	p *= 7.0;
	float a = atan(p.y,p.x);
	float r = sqrt(dot(p,p));
	if(mod(activeTime, 2.0 * halfPhase) < halfPhase)
		timeMorph = mod(activeTime, halfPhase);
	else
		timeMorph = (halfPhase - mod(activeTime, halfPhase));
	timeMorph = 2.0*timeMorph + 1.0;
	float w = 0.25 + 3.0*(sin(activeTime + 1.0*r)+ 3.0*cos(activeTime + 5.0*a)/timeMorph);
	float x = 0.8 + 3.0*(sin(activeTime + 1.0*r)+ 3.0*cos(activeTime + 5.0*a)/timeMorph);
	col = vec3(0.1,0.2,0.82)*1.1;
	fragColor = vec4(col*w*x,1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando3 - 0.5) * 2.0);
    p = p / z;
    float a = (mando4 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    mainImage_orig(fragColor, p + c0);
}
