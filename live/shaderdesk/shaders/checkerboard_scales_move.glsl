// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a checkerboard pattern with scales using weighted sums and simulates movement of the world.
float getCheckerboard(vec2 uv) {
	if (uv.x > 0.5) {
		if (uv.y > 0.5) {
			return 1.0 ;
		} else {
			return 0.0 ;
		}
	} else {
		if (uv.y > 0.5) {
			return 0.0 ;
		} else {
			return 1.0 ;
		}
	}
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 world = fragCoord.xy / iResolution.xy;
	world.x = world.x + iTime/16.0 ;
	world.y = world.y + sin(mod(iTime, 6.2)) / 4.0 ;
	vec2 uv1 = mod(world*8.0, 1.0) ;
	float colorComp1 = getCheckerboard(uv1) ;
	vec2 uv2 = mod(world*16.0, 1.0) ;
	float colorComp2 = getCheckerboard(uv2) ;
	vec2 uv3 = mod(world*32.0, 1.0) ;
	float colorComp3 = getCheckerboard(uv3) ;
	float colorComp = (4.0*colorComp1 + 2.0*colorComp2 + colorComp3) / 7.0;
	float red = clamp(colorComp-0.05, 0.0, 1.0) ;
	float green = clamp(colorComp, 0.0, 1.0) ;
	float blue = clamp(colorComp+0.1, 0.0, 1.0) ;
	fragColor = vec4(red,green,blue,1.0);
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
