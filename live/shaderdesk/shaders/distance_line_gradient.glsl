// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that calculates the distance of a point to a line and applies a color gradient based on the distance, creating a gradient effect.
float distToLine(vec2 a, vec2 b, vec2 p)
{
	vec2 topA = p - a;
	vec2 topB = b - a;
	float t = dot(topA, topB ) / (topB.x*topB.x + topB.y*topB.y);
	vec2 np = a + t * topB;
	return length(np - p);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec4 p1 = vec4(1,0,
				   0, iResolution.y * 0.5);
	vec4 p2 = vec4(1,0,
				   iResolution.x, iResolution.y * 0.5);
	p1.xy = vec2(1.0,sin(iTime) * 6.0);
	p2.xy = vec2(1.0,cos(iTime*1.4+3.2));
	p1.xy = p1.xy / p1.x * iResolution.x;
	p2.xy = p2.xy / p2.x * iResolution.x;
	vec2 a,b,c,d;
	vec2 ln = p2.zw - p1.zw;
	if(dot(ln,p1.xy) > 0.0)
	{
		a = p1.zw - p1.xy;
		b = p1.zw;
		c = p2.zw;
		d = p2.zw + p2.xy;
	}
	else
	{
		d = p1.zw + p1.xy;
		c = p1.zw;
		b = p2.zw;
		a = p2.zw - p2.xy;
	}
	float t = fragCoord.x / iResolution.x;
	vec2 p = 0.5 *((2.0*b) +
				   (-a+c)*t +
				   (2.0*a-5.0*b+4.0*c-d)*t*t +
				   (-a+3.0*b-3.0*c+d)*t*t*t );
	float dist = length(p - fragCoord.xy) * 0.01;
	fragColor = vec4(1.0);
	fragColor.rgb = vec3(1.0 - dist);
    fragColor.r = dFdx(fragColor.g)*100.0;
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
