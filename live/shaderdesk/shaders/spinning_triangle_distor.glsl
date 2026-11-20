// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Scale
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that applies a spinning triangle effect with unnecessary distortion and rotation
const float sqrt3 = 1.73205080756888;
vec2 rotate(vec2 v, float t)
{
	mat2 m1 = mat2(1,0,0,1);
	mat2 m2 = mat2(-0.5, sqrt3*0.5, -sqrt3*0.5, -0.5);
	mat2 m = m1*(1.0 - t) + m2*t;
	float det = m[0][0]*m[1][1] - m[1][0]*m[0][1];
	return m*v/det;
}
float tri_dist(vec2 uv)
{
	return max(uv.y, abs(uv.x)*sqrt3*0.5 - uv.y*0.5);
}
const mat3 rect2tri = mat3(
	2.0*sqrt3, 0.0, 0.0,
	-sqrt3, -3.0, 0.0,
	-sqrt3, 1.0, 1.0
);
const mat3 tri2rect = mat3(
	sqrt3/6.0, 0.0, 0.0,
	-1.0/6.0, -1.0/3.0, 0.0,
	2.0/3.0, 1.0/3.0, 1.0
);
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	float scale = 32.0 * (0.2 + 1.6 * mando1);
	vec2 uv = (fragCoord.xy - iResolution.xy/2.0)/scale;
	float t1 = iTime/10.0;
	uv = vec2(uv.x + 5.0*sin(t1 + uv.y/10.0), uv.y + 5.0*sin(1.3*t1 + uv.x/10.0));
	vec2 rot = vec2(cos(t1), sin(t1));
	uv = mat2(rot.x, rot.y, -rot.y, rot.x)*uv;
	vec2 rect = (tri2rect*vec3(uv, 1.0)).xy;
	vec2 wrap = rect - floor(rect);
	vec2 flip = (wrap.y < wrap.x ? wrap : wrap.yx);
	vec2 uv2 = (rect2tri*vec3(flip, 1.0)).xy;
	vec2 t2 = iTime*vec2(1.0, 1.3);
	float phase = dot(sin(uv/5.0 + t2), vec2(1.0))/4.0;
	float t3 = mod(iTime/16.0 + phase, 1.0);
	float d = tri_dist(rotate(uv2, t3));
	float fw = fwidth(d)*0.5;
	float mask = smoothstep(1.0 - fw, 1.0 + fw, d);
	float t4 = 0.0;
	vec3 color1 = vec3(t4, t4, 0.0);
	vec3 color2 = vec3(1.0, 1.0 - t3, 0.0);
	vec3 color = mix(color1, color2, mask);
	fragColor = vec4(color, 1.0); return;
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
