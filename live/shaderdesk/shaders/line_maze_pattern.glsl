// Mando: 4 = Zoom
// Mando: 1 = Width
// Mando: 2 = Thickness
// Mando: 3 = Height
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a pattern of lines and dots on the screen, with the density of the elements controlled by a random function.
#define width (8.0 * (0.2 + 1.6 * mando1))
#define height (8.0 * (0.2 + 1.6 * mando3))
#define thickness (0.01 * (0.2 + 1.6 * mando2))
float drawLine(vec2 p, vec2 a,vec2 b) {
	p -= a, b -= a;
	float h = clamp(dot(p, b) / dot(b, b), 0.0, 1.0);
	return length(p - b * h);
}
float rand(vec2 co){
	return fract(sin(dot(co.xy, vec2(12.9898, 78.233))) * 43758.5453);
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord) {
	vec2 uv = fragCoord / iResolution.y;
	float color = 0.0;
	float stepW = 1.0 / width;
	float stepH = 1.0 / height;
	int x = int(uv.x * width);
	int y = int(uv.y * height);
	vec2 p = vec2(float(x) * stepW, float(y) * stepH);
	vec2 a = p;
	vec2 b = vec2(p.x + stepW, p.y + stepH);
	if (rand(p) > 0.5) { 
		a.x = p.x + stepW;
		b.x = p.x;
	}
	float distance = drawLine(uv, a, b);
	float line = smoothstep(thickness / 2.0, thickness / 2.0 - (1.0 / iResolution.y), distance);
	color += line;
	fragColor = vec4(color);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando4 - 0.5) * 2.0);
    p = p / z;
    mainImage_orig(fragColor, p + c0);
}
