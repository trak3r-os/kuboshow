// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a bubble gum texture with moving blobs and a final color blend.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
	float time = iTime*1.25;
	float blob1x = (-0.5+sin(time*0.8)/3.0);
	float blob1y = (-0.5-cos(time*2.2)/3.0);
	float blob1  = sqrt(pow(uv.x+blob1x,2.0)*2.5+pow(uv.y+blob1y,2.0));
	float blob2x = (-0.5+sin(time*0.7+0.3)/3.0);
	float blob2y = (-0.5-cos(time*1.0-0.2)/3.0);
	float blob2  = sqrt(pow(uv.x+blob2x,2.0)*2.5+pow(uv.y+blob2y,2.0));
	float blob3x = (-0.5+sin(time*1.5+0.6)/3.0);
	float blob3y = (-0.5-cos(time*0.4-0.85)/3.0);
	float blob3  = sqrt(pow(uv.x+blob3x,2.0)*2.5+pow(uv.y+blob3y,2.0));
	float final = (1.0-(blob1*blob2*blob3)*16.0+1.0)/2.0;
	vec3 gum = vec3((final)*1.0+final*0.8*abs(-final+0.1),-(final*-1.0*abs(final)),(final*1.0));
	fragColor = vec4(clamp(-gum.brr/16.0*2.0,0.0,1.0)+clamp(gum.rgb,0.0,1.0),1.0);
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
