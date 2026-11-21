// Título: Hello-2 Color Fade HDD
// Autor: Hanley
// Copied from https://www.shadertoy.com/view/XdK3DD
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k


vec3 customColor() {
	return vec3(0.8,0.5,0.8);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
	
	float u_time = iTime;

	// Core Code
	float r = abs(sin(u_time));
	float g = abs(sin(u_time*0.3));
	float b = abs(sin(u_time*0.7));
	fragColor = vec4(r,g,b, 1.0);

	// ShaderToy Specific Output Settings
	//fragColor = gl_FragColor;
}
